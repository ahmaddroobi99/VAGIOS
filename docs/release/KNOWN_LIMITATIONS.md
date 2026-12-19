# Known limitations

> Describes: branch `integrate/finish-2026-11-22` at `520d5234fb4cbdc499c1f60d6b68af4d57154c07` (base `main` 19b68814), written 2026-11-27.
> Edition: 1 (code batches still in progress are listed under "Not in this candidate yet").

State: release candidate; automated checks pass at `520d5234` ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md));
human acceptance pending. This page says what the candidate does not do, or does not do reliably, and what happens
instead. It is grouped for a user. Every row was built and tested on fakes at most: nothing here was tried at the
microphone, the speakers, the real Firefox or the desktop.

Sources: [docs/KNOWN_LIMITS.md](../KNOWN_LIMITS.md) (written for `250b2449`; section 9 lists what changed since),
the open rows of [REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) (cited as `table ID`), the review
findings of [SECURITY_REVIEW.md](SECURITY_REVIEW.md) (cited as SEC-n, Rn, Sn), and the machine
([docs/ENV.md](../ENV.md)).

## 1. Before anything else

- **Nothing was accepted live.** The 38 checks of [docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md)
  are all pending. What happens instead: you are the first to see each feature work on this desktop. Write each result
  in that checklist.
- **The Voice OS you run is not this candidate.** The main checkout `/home/ahmad/Desktop/OS`, which the menu entry
  starts, is at `main` 19b68814. The candidate is a local branch; merging it is your decision
  (`RELEASE_CHECKLIST.md` of this edition).
- **The effect guard is off** (S4). What happens instead: every action still goes through the gateway, its tier and
  its approval; the guard, the second line, neither records nor refuses. Its mode is your decision
  ([SECURITY_REVIEW.md](SECURITY_REVIEW.md) §7).

## 2. Speech

| limit | what happens instead | source |
|---|---|---|
| A spoken "stop" is not heard while a step runs or while she speaks. | Press **Stop** in the details window, or Escape there: both cancel at once and cut a spoken reply short. | S3; base SPEC-4.2.2, spec-milestones M1.5, T14.3 (wave 4, W4-D) |
| She does not listen while she speaks, while a command runs, or while you hold Space. | Wait for the reply, then speak. A reply is not held back while you talk (base SPEC-4.3.3). | [docs/USER_GUIDE.md](../USER_GUIDE.md) §2 |
| A low-confidence transcript of a risky command is not asked about again. | Its tier and approval still apply: nothing of tier 2 or 3 runs without your "approve" or "approve submit". | detailed-a VOI-006, detailed-b AT-I (batch W2-E, not merged) |
| While a tier-2 question waits (15 seconds), a bare "approve" needs no name. | Voice OS has no speaker recognition, so another voice in the room saying "approve" in that time counts. "approve submit" (tier 3) needs her name: "Layla, approve submit". How a hands-free tier-2 approval should be worded is your decision. | p7-p8 REQ-P7-006.4 |
| For 8 seconds after a reply, the next words act once without the name. | Talk near the microphone in those 8 seconds can act (an everyday sentence can be taken as a search). Nothing of tier 2 or 3 runs without its approval. | [docs/USER_GUIDE.md](../USER_GUIDE.md) §2 |
| English only; no speech-rate setting; the voice you choose ("ryan voice") is not kept across a restart. | She starts with Amy (Piper `en_US-amy-medium`), or espeak's female voice when Piper is missing. | base SPEC-4.3.4 (wave 4, W4-C) |
| "No, I meant Firefox" is not understood. | A "Did you mean …?" question takes only yes or no; say the command again. | detailed-a VOI-008 (wave 4) |
| A reply that could not be played is not shown in the window. | It is logged on standard error as "could not speak" (`tests/test_speech_health.py::SpeakTests::test_both_engines_failing_returns_false_and_logs_could_not_speak`); the reply still shows in the window. | base SPEC-6.12 |
| A missing speaker is not said when the window starts. | `./voice-os check` lists the speakers and says when there is none. | base SPEC-4.3.1 |
| A microphone unplugged while she listens: no automated test. | Unknown. A microphone missing at start is said ("No microphone is available."); its fix is [docs/runbooks/no-microphone.md](../runbooks/no-microphone.md). | [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6 |
| Stop-to-last-effect time was never measured live (target under 500 ms). | On fakes a helper that ignores the polite signal is ended within half a second. | S2 |

## 3. Desktop

| limit | what happens instead | source |
|---|---|---|
| X11 only; Wayland is not supported. | `xdotool`, `wmctrl` and `xprop` cannot see or drive other windows under Wayland. `./voice-os check` prints a "Desktop session" line that warns on Wayland; log in to an X11 (Xfce) session. | [README.md](../../README.md) "Supported desktop"; detailed-a DES-010 |
| No resize to halves, no moving windows between screens or workspaces. | Maximize, minimize, focus and switching windows work. | detailed-a DES-002 (wave 3, W3-C) |
| 24 acting capabilities report success without checking the effect. | The reply says what was done, not that it was seen to happen. The list is pinned by `tests/test_c0_ratchets.py::RatchetTests::test_capabilities_that_act_without_an_effect_check_are_only_the_known_ones`. | p7-p8 REQ-P8-006.4, spec-milestones M2.4 (wave 3, W3-A1) |
| A repeated tier 0 or tier 1 command runs twice. | By design: `tests/test_voice_conditions.py::ActorProbeTests::test_a_tier_two_step_waits_and_a_repeated_low_tier_step_runs_twice`. A repeated approved step does not run twice. | [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6 |
| A terminal is never typed into, and dictation writes only into Firefox, text editors and VS Code. | She says "I can dictate into Firefox, text editors and VS Code, not …". | [docs/USER_GUIDE.md](../USER_GUIDE.md) §3 |
| Started from VS Code's terminal, she cannot control the browser's player (an AppArmor rule). | She says so. Start Voice OS from the applications menu. | [docs/USER_GUIDE.md](../USER_GUIDE.md) §7 |
| The orb, its colours and the details window were never seen on the screen. | Tested with fakes only (`tests/test_orb.py`). | MANUAL-PENDING |

## 4. Browser

| limit | what happens instead | source |
|---|---|---|
| Firefox is the only browser. | Voice OS opens, reads and drives Firefox only. A second browser is your call. | spec-milestones S17.1-3/4 |
| The Bridge add-on is off until you pair it. | Without it, pages are read by OCR and window titles, and two tabs with the same title are told apart less surely. Pairing: [docs/runbooks/bridge-not-paired.md](../runbooks/bridge-not-paired.md). | HW-1.1 |
| The Bridge reads the top frame only. | Controls inside an iframe (embedded forms, sign-in boxes, players) fall back to accessibility and OCR, where icon buttons cannot be named (`tests/test_release_docs.py::BridgeFrameTests::test_the_bridge_manifest_reads_the_top_frame_only_and_known_limits_says_so`). | next-steps E-3 |
| The add-on trusts whatever listens on 127.0.0.1:47863 once paired; the server never proves it holds the token. | Page data and the token go to whatever answers on that port. A challenge is being built. | p7-p8 NFR-002.3 (batch W2-C, not merged) |
| A page matched by its title alone, when its address cannot be read, counts as reached. | The reply says it reached the page. Whether that should read as unverified is your decision. | p7-p8 REQ-P8-006.8 |
| "Which is the official one" can name a look-alike add-on. | **Do not rely on that answer** at `520d5234`: it calls the listing named exactly as you said official, whatever its users or publisher. Check the publisher and the user count she reads in the "approve submit" question. Nothing installs without "approve submit". | SEC-1 (P1, batch W2-0a, not merged) |
| After a tie between listings, "never mind" can pick a listing whose publisher is named so. | You then hear a tier-3 question for that listing. Say "reject" or "stop": nothing installs. | SEC-2 (batch W2-0a) |
| An add-on is installed only into a throwaway profile (`state/firefox-m3-profile`), never your daily Firefox. | By decision. Opening an add-on's page without installing it, or its settings, is not built. | base SPEC-2.2.3, SPEC-2.2.6 |
| No download capability. | She does not save files from the web. | next-steps E-5 (needs a new add-on permission: your decision) |
| Robot checks and sign-ins are never worked around. | Voice OS does not sign in and does not solve a robot check; you do those yourself. | AGENTS.md §6; [README.md](../../README.md) "Start" |

## 5. Files and forms

| limit | what happens instead | source |
|---|---|---|
| A spoken fill such as "my address is 12 main street" can propose Firefox's address bar as the field. | At `520d5234`, read the preview before you say "approve". Fixed after this SHA (W2-0b, merged at `66cb05fa`). | R3 |
| On a long form, the last fields and the submit button can be missed. | "There is no submit button" or fields not named; nothing is pressed. Fixed after this SHA (W2-0b). | R4 |
| A required field left blank still lets submit be asked. | Phone, date and number formats are checked first; read the preview. | base SPEC-2.4.7 |
| Form values are not kept as a draft. | Only what a fill did is kept, not the values; an interrupted fill is said again. Keeping personal values on disk is your decision. | base SPEC-2.5.5 |
| One profile (`state/profile.json`); resumes are not tailored to a job. | Resumes are drafted from your written facts only; nothing is invented. | base SPEC-2.5.3, SPEC-2.5.4 |
| "previous field" in the window's dictation and moving between cells of a sheet are not tested. | Tested in listen mode only. | base REQ-RS-2b |
| Files and folders in `state/` that existed before Voice OS made them private keep their old modes. | New files are mode 600, new folders 700. `chmod 700 /home/ahmad/Desktop/OS/state` once closes the old ones; your choice. | detailed-b MEM-001 |
| An undo checks a file back by its identity at the old name only. | The undo reply can count a file back that it did not test separately. | S13 |

## 6. Coding agents and models

| limit | what happens instead | source |
|---|---|---|
| Coding agents (Codex, Claude Code) run as read-only jobs. | They explain and check; they never edit. Edits by agents in a worktree per task are your decision. | detailed-a DEV-011, PLN-011 |
| A pipeline has at most three steps, and only one runs at a time. | A fourth step or a second pipeline is refused before anything starts (`tests/test_agentpipes.py::PlanTests::test_a_fourth_step_or_a_second_pipeline_is_refused_and_nothing_waits`). | [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6 |
| No real agent process ran in any test; what Codex's read-only sandbox may read was never verified. | Stand-in processes in every test. | S15; HW-3.1 to HW-3.4 |
| Commit, push and merge by voice are not built. | She reports the git states (ahead, behind, merged); you run git yourself. | detailed-b AT-N |
| With no model ready, open requests are not understood. | Fixed commands still work; plans say "Complex task planning is unavailable" (`tests/test_autonomy.py::LoopTests::test_no_model_means_fixed_commands_only`). | [docs/runbooks/model-chain-empty.md](../runbooks/model-chain-empty.md) |
| A local model is used only when it fits in free memory. | On this 7.4 GiB laptop it often does not; the cloud chain answers if a key is present, else fixed commands only. | [docs/ENV.md](../ENV.md); FINAL_INTEGRATION_CERTIFICATION §3 |
| A connection cut in the middle of a provider's answer raises out of the model chain. | No reply for that question, and the next provider is not asked. Say it again. | R2 (batch W2-F, not merged) |
| No spend cap per provider. | Spend is logged in `state/logs/model-usage.jsonl` and said in "model status". | detailed-b LLM-004, NFR-012 (batch W2-F) |
| A local model request already in flight is not interrupted by Stop. | Its late answer is discarded. | S10 |
| OpenRouter may run a model on another company's host. | Nothing pins the host; your choice. | [docs/USER_GUIDE.md](../USER_GUIDE.md) §7 |

## 7. Memory and history

| limit | what happens instead | source |
|---|---|---|
| "forget that", "forget the context" and the other memory forgets delete at once, with no question. | The item is gone; there is no undo. | C1 finding I-8; base SPEC-2.6.8 (batch W2-A, not merged) |
| Retention counts from when an item was written, not from its last use. | An item you use often can still expire. | p7-p8 REQ-P8-005.8 (batch W2-A) |
| Task history keeps the newest 200 tasks; no retention setting and no export. | "forget my task history" deletes the counted tasks after "approve submit". | detailed-b MEM-006, next-steps F-5 (batch W2-G) |
| `state/audit.jsonl` is never rotated. | It grows; delete or move it yourself while Voice OS is closed. | S16 |
| Forgotten task rows are scrubbed, but SQLite's rollback journal is not zeroed, and rows forgotten before 2026-11-25 stay in free pages until a `VACUUM`. | Low, at the file-system level. | Phase 9 security review, notes |
| `./voice-os run` keeps tasks in memory only. | After a crash there, every step of the cut-off round counts as "may have happened". | [docs/USER_GUIDE.md](../USER_GUIDE.md) §6 |
| A restarted plan does not reopen the page an earlier step produced. | Interrupted tasks wait for you; nothing re-runs on its own. | p7-p8 REQ-P8-004.4 (wave 3, W3-B) |

## 8. Platform and machine

| limit | what happens instead | source |
|---|---|---|
| Developed and tested on one laptop: Ubuntu 26.04, Xfce under X11, Intel Core i3-N305, 7.4 GiB RAM, Python 3.14. | Another machine is untested. | [docs/ENV.md](../ENV.md) |
| Memory is tight. | Voice OS refuses to start Firefox, VS Code or an app when the start would leave under 15 % of memory free while swap is under 25 % free (`memwatch.MEM_FLOOR`, `SWAP_FLOOR`), and says why. | [docs/USER_GUIDE.md](../USER_GUIDE.md) §7 |
| earlyoom can end the desktop session by killing the session D-Bus daemon. | It did on 2026-10-30. The avoid-list change needs `sudo`: your decision ([docs/SECURITY_REVIEW.md](../SECURITY_REVIEW.md) §4). | [docs/ENV.md](../ENV.md) |
| One Voice OS per checkout. A second checkout (a worktree) runs its own beside it. | Two orbs, both using the microphone, each with its own `state/`. `./voice-os memory` lists them. | [docs/USER_GUIDE.md](../USER_GUIDE.md) §7 |
| No background service. | Schedules and reminders stop when Voice OS quits. | [README.md](../../README.md) "Configure, disable, update, and uninstall" |
| Installing a package or downloading a model is never done by Voice OS. | `./voice-os check` names what is missing; the runbooks give the command, which waits for your word. | AGENTS.md §3; [docs/runbooks/](../runbooks/README.md) |

## 9. Documents that describe an older commit

These pages were written for `250b2449` or earlier and say things the candidate changed (review finding R9 and
part A's findings). The release documents of this folder describe `520d5234`; where they differ, these are right.

- [docs/KNOWN_LIMITS.md](../KNOWN_LIMITS.md) §2.1 and [README.md](../../README.md) "Supported desktop" say
  `./voice-os check` does not read the session type: at `520d5234` it prints a "Desktop session" line.
- docs/KNOWN_LIMITS.md §2.3 says `check` lists microphones but not speakers: it lists speakers.
- README "Prerequisites" says `check` exits 1 only for a model, a tool, the microphone or GTK: it also exits 1 when
  the CPU or memory cannot be read ([docs/runbooks/host-not-read.md](../runbooks/host-not-read.md)).
- docs/KNOWN_LIMITS.md §2.2 says a tie between add-on listings ends in an error and "which is the official one" is
  not answered: a tie is asked as a choice and the question is answered (with SEC-1 open).
- docs/KNOWN_LIMITS.md §2.4 says "review all fields" is not a phrase and formats are not checked: both are in the
  candidate (feat/form-review-and-checks).
- docs/KNOWN_LIMITS.md §2.7 says "what changed" does not say commits not pushed or the merged state: it does.
- [docs/USER_GUIDE.md](../USER_GUIDE.md) "Status" describes `663e4fa` (2026-11-02); its §5 table puts `force quit
  mousepad` and "forget task history" under `approve` (tier 2), while the catalogue gives `force_stop_app` tier 3 and
  the code asks "approve submit" to forget the task history.
- README and USER_GUIDE §1 name the Settings button "Quit Voice OS"; the window's button reads "Quit Layla".

## 10. Not in this candidate yet

These batches change limits above; none is merged into `520d5234`. State on 2026-11-27 from
`state/verification/mission-2026-11-25/COORDINATOR_NOTES.md` and `merged.txt` (main checkout):

| batch | limits it addresses | state |
|---|---|---|
| W2-0a review-fixes-security | SEC-1, SEC-2, S8; the guard's mode said by `check` | on `fix/phase9-security`, not merged |
| W2-0b review-fixes-reliability | R3, R4; `arecord -l` with a time limit | merged into the integration branch at `66cb05fa` on 2026-11-27, after this SHA |
| W2-A confirm-forgets | memory forgets and `discard_change` ask first; retention from last use | on `authz/confirm-forgets`, not merged |
| W2-C bridge-challenge | the server proves the token to the add-on | on `feat/bridge-challenge`, not merged |
| W2-F budget-and-guards | R2; a spend cap (it caps only the cost a provider reports, so a provider that reports none is never capped) | on `feat/budget-and-test-guards`, not merged |
| W2-B private-fields, W2-D stop-anywhere, W2-E heard-right, W2-G task-history | private fields; Stop everywhere; low-confidence risky commands; retention and export | not merged; W2-B and W2-G not started at 10:09 MST |
| waves 3 and 4 | effect checks, plan recovery, windows, spoken stop while working, voice settings, measurements | planned, not started |

The full list of rows per batch is [REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §5.
