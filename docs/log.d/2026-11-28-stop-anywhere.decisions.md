# Decisions, batch stop-anywhere (feat/stop-anywhere), 2026-11-28

## S1. Stop on a full disk: a job's group is signalled before its record is saved

- **Found:** the re-check of W2-0a (2026-11-28, `review-fixes-security/review-r3-recheck.json`, probe
  `test_zz_probe_recheck3_fulldisk.py`): `agentjobs.Board._cancel` marked the job cancelled in memory, then saved its
  record, then signalled its process group. On a full disk the save raised, so nothing was signalled, `Board.stop_all`
  did not catch it (the rest of the running jobs were not reached either, and the error reached Stop's caller), and a
  second Stop did not see the job (it was already cancelled in memory). The job's processes ran on.
- **Decision:** `_cancel` marks, then sends SIGTERM to the group (while it is the job's own, as before), then saves the
  record; a save that fails is said in one line on stderr (`agentjobs: could not save job <id>: <error>`, the line the
  watcher's `_finish` already writes) and the cancel goes on: with ``wait`` the group is waited for and SIGKILLed after
  the grace time as before. The watcher saves the record again when the job's first process has ended. So
  `Board.stop_all` goes on to the next job and counts the job as stopped, and Stop says "Stopped.".
- **Alternatives:** catch the OSError only in `stop_all` (the guarded `Board.cancel` and the pipelines' `_cancel` calls
  would still leave the job unsignalled; `Pipelines.cancel`'s fallback `_cancel(handed, wait=False)` suppresses the
  error and the job ran on); save after `_end_group` (the record would wait for the grace time, and a Voice OS killed
  in that time leaves a "running" record of a job it cancelled).
- **Behaviour:** on a healthy disk nothing the person sees changes (the record is written a few microseconds later, after
  the SIGTERM). On a full disk Stop ends the jobs instead of leaving them running.
- **Evidence:** `docs/log.d/2026-11-28-stop-anywhere.testlog.md` S1.

## S2. `voice-os stop`: a request file the running window answers with its own Stop (detailed-b SEC-007)

- **Decision:** `voice-os stop` writes `state/stop.request` (private: `lifecycle.ask_running_window`, the path the
  second launch's show-details request takes, folder 700, file 600) and waits up to 2 s (`__main__.STOP_WAIT`) for it
  to go. The window's 0.7 s timer (`Panel._follow`) takes it (`lifecycle.take_request`) and calls `Panel.stop_now`,
  the Stop button's own method (cancel token, `Actor.halt`: helper process groups, dictation, waiting approvals,
  agent jobs). Taken: "Stopped." on stdout, exit 0. Not taken: the command removes its own request, says "Voice OS is
  not running, so nothing was stopped." on stderr, exit 1. With no state folder nothing is written (no Voice OS can
  run there: its lock is in that folder). `Panel.run` drops a request left before the start, as it drops a stale
  show-details request.
- **Only stops:** the subcommand takes no phrase and no option (argparse refuses extra words), and the window maps the
  file to `stop_now` and nothing else: it cannot start, approve or confirm. No focus is needed.
- **Alternatives:** a signal to the pid in `state/panel.lock` (SIGUSR1): a stale pid may be another program's, and
  GLib signal handlers are already the quit path; a socket or D-Bus name: a new listener and a new attack surface for
  one bit of information; probing the single-instance lock to learn whether Voice OS runs: holding it even briefly
  can make a Voice OS that starts at that moment think one is running and exit.
- **Keyboard shortcut:** documented in `docs/USER_GUIDE.md` §4 (Xfce Application Shortcuts); binding it is Ahmad's
  desktop setting and is not changed here.
- **Behaviour:** new command; nothing that exists changes. Live check: `docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` HW-4.11
  (MANUAL-PENDING).
- **Evidence:** testlog S2.

## S3. The orb's Stop and Reject controls (detailed-b UI-004), written before the code

- **Old behaviour:** while Voice OS works (lamp Working) the orb's input shape is empty: every click passes through to
  the window under it, so the orb has no Stop; Stop is only the details window's button, Escape there, a spoken stop
  between commands, and (S2) `voice-os stop`. While an approval or a question waits the orb has no control: a left
  click switches listening, a right click shows the details window.
- **New behaviour:** while Voice OS works the orb shows a small **Stop** box at its top right, and that box alone takes
  clicks (the input shape is the box; the rest of the orb still lets clicks through, so a click Voice OS makes under
  the orb lands unless it lands on that box). A real left click on it runs `Panel.stop_now`, the Stop button's own
  method. While an approval or a question waits (the orb's approval line is not empty) the orb shows a **Reject** box
  in the same place; a real left click on it runs `Panel.reject_now`: the word "reject" through `_hands_free_act`,
  the turn words heard hands-free take, so it refuses exactly what the spoken "reject" refuses. Clicks from xdotool's
  virtual pointer (Voice OS's own) still do nothing anywhere on the orb. Everywhere else on the orb left and right
  click do what they did.
- **Not added:** an Approve control (the approval words stay spoken or typed; an Approve button is the owner's
  decision). Neither control can start, approve or confirm anything: Stop is the Stop button, Reject is "reject".
- **Regression tests:** `tests/test_orb.py::WindowTests::test_a_real_click_on_stop_reaches_it_while_voice_os_works`,
  `::test_reject_shows_only_while_a_question_waits` (no state with or without a waiting approval shows anything but
  Stop, Reject or nothing), `PaintTests::test_the_control_is_drawn_where_it_takes_clicks`,
  `tests/test_stop_anywhere.py::OrbControlTests`. The existing
  `WindowTests::test_clicks_pass_through_while_voice_os_works_and_a_reply_grows_the_orb_upward` asserted an empty
  input shape while working; it now asserts that only the Stop box takes clicks (the circle and the text let them
  through), the behaviour this item was meant to change.
- **Alternatives:** keep the empty shape and put Stop in a second small window beside the orb (one more window that
  every window search must skip, for the same result); stop on any real click on the working orb (a click meant for
  the window under it would stop the work).
- **Evidence:** testlog S3.

## S4. A spoken stop is heard while a command runs in hands-free mode (S3 of the coordinator, 2026-11-28), written before the code

Authorisation-visible: it changes when the microphone records.

- **Old behaviour:** in hands-free mode the microphone does not record while a command runs (`Panel._hands_free_ready`
  is false while `_worker_alive`), so a spoken "stop" is not heard until the command is over; the hands-free loop runs
  the command on its own thread (`HandsFree.once` calls `act`), so it cannot listen meanwhile.
- **New behaviour:** in hands-free mode the loop runs the command on a worker thread of its own and, until it is done,
  records only while `Panel._stop_ready` holds: hands-free on, the window open, the command running, Space not held,
  not in draft mode, Layla not speaking and not within the echo guard after she spoke (`_quiet_until`), and the
  microphone delivering sound. What it hears is decoded with the paused grammar (`decode_hold(..., "paused")`: the stop
  words and her name with resume, nothing logged). A stop word (`handsfree._STOP`, the words `Gate.admit` takes
  without her name) cancels the command's token at once and runs `Panel.stop_now`, the Stop button's own method, on
  the window's thread. Every other utterance is dropped where it was decoded: not acted on, not queued, not shown, not
  printed to the log, not in the history or the audit file. While the command runs and this listening is on, the
  Working line ends "The microphone is on." (the orb's red dot).
- **Unchanged:** while Layla speaks, and for the echo guard after, nothing is recorded (her own voice must not stop
  her): said in `docs/KNOWN_LIMITS.md` §2.3 and `docs/USER_GUIDE.md` §4. Push-to-talk mode (hands-free off) records
  nothing without the key. A command started by holding Space is not listened over (the loop did not start it).
  A lost microphone is not tried again until the command is over.
- **Regression tests:** `tests/test_stop_anywhere.py::SpokenStopTests::test_stop_said_while_a_command_runs_stops_it`,
  `::test_other_words_heard_while_a_command_runs_are_dropped_and_logged_nowhere`,
  `::test_nothing_is_heard_while_layla_speaks`, `::test_push_to_talk_does_not_record_while_a_command_runs`,
  `::test_the_lamp_and_the_orb_say_the_microphone_is_on_meanwhile`; the existing hands-free loop tests
  (tests/test_handsfree.py, test_layla.py, test_mic_lost.py, test_listening_pins.py, test_ws_voice.py) build the loop
  without `stop_ready` and keep the old single-thread turn.
- **Resources:** one short-lived thread per hands-free command (the command's own; the loop's thread listens), as the
  held button's `_worker` already has; no new process.
- **Alternatives:** a second, always-on recorder for stop only (two arecord processes on one device, and listening
  while she speaks); listening for any command meanwhile (a second command would race the first and take the
  approval's place, reviews of 2026-11-14).
- **Evidence:** testlog S4; live check MANUAL-PENDING (numbered steps there).

## S5. Stop and Pause with a lost microphone say it is off (F4 of the review of mic-lost, 2026-11-28)

- **Decision:** `Panel.stop_now` and `Panel.toggle_pause` ask `HandsFree.delivering()` before they put the lamp back:
  while hands-free runs but no sound comes, Stop shows "Stopped. " and the resting line of a lost microphone
  (`_resting()`: Idle, `MIC_LOST_LINE`, "The microphone is off."), and Pause shows `_resting()` itself. With sound the
  lines are as before. What Stop and Pause do is unchanged; only the line and the lamp change.
- **Alternatives:** a Paused lamp with the lost line (the next miss redraws `_resting()`, which puts the lost
  microphone first, so the lamp would flip from Paused to Idle within 8 s); leaving it to the next miss (the lamp says
  the microphone is on for up to `LOST_MAX_PAUSE`, which the item forbids).
- **Evidence:** testlog S5. `docs/status.d/mic-lost.md` still holds F4's open checkbox: it is W5-B's file, so this
  batch does not edit it (the integrator ticks it when both are merged).

## S6. The start log says the effect guard's mode (SEC-3 remainder, handed over by W2-0a)

- **Decision:** in `Panel.__init__`, directly after `authgate.limit(guard_setting())`, one start-log line through
  `_life`: `Effect guard (config/agent.txt): <mode>`, the words `voice-os check` prints (`__main__`, `check`). The
  mode written is `authgate.LIMIT`, the one now in force (`limit` maps anything else to "off", as `guard_setting`
  already does), so the line can never name a mode the process does not run with. It reports and changes nothing.
- **Alternatives:** calling `guard_setting()` a second time for the line (reads the file twice; a change between the
  two reads would log a mode not in force); a helper function around both lines (the literal call in `__init__` is
  pinned by `tests/test_effect_guard.py::...::test_each_composition_root_passes_the_person_s_setting_on`).
- **Evidence:** testlog S6.

## S7. While Voice OS works the orb's box is Stop, even with a question still on its approval line (finding S1 of review r1)

- **Found:** the review of 2bb5d793 (probe `StaleRejectProbe`): after "approve" the approved action (a form fill, a
  file save) runs while the orb's approval line still holds the question (it is refreshed by `_apply_board` only
  after the turn). `OrbModel.view` let the approval line win over Working, so the orb offered **Reject**, and a click
  on it did nothing (`reject_now` → `_hands_free_act` returns while the worker is alive), with no Stop on the orb.
- **Decision:** Working wins: `control = "Stop" if state == "Working" else ("Reject" if approval_text else "")`. Stop
  is the Stop button's own path and also drops whatever waits (`Actor.halt`), so nothing a Reject could refuse is
  lost. While nothing works and a question waits the box is Reject, as before. The title still shows the question
  until the line is refreshed (unchanged here).
- **Alternatives:** clear the orb's approval line before `accept` in `_hands_free_act` and `_worker` (two more paths
  to keep in step, and a Reject during Working would still be dead whenever a step itself asks); make `reject_now`
  stop a busy worker (Reject would then be a second Stop under another name).
- **Regression tests:** `tests/test_stop_anywhere.py::OrbControlTests::
  test_while_an_approved_form_fill_runs_the_orb_offers_stop_not_reject` (the reviewer's probe, the window's real
  `_hands_free_act`), `::test_while_an_approved_file_save_is_written_the_orb_offers_stop_not_reject` (the runtime's
  approved step: Stop at the moment `makefiles._write_new` writes the file; the second path of the coordinator's
  answer 1); `tests/test_orb.py::PaintTests::test_the_control_is_drawn_where_it_takes_clicks` asserted
  Reject for Working plus an approval line, the state this finding is about: it now asserts Stop there and Reject for
  the Approval state.

## S8. The owner's eight Stop cases, and a start log that tells "stop requested" from "stopped" (finding C1 of review r1)

- **Item:** W2-D "The owner's acceptance cases for Stop" (DIRECTIVE_11_FINAL_EXECUTION.md section 5), not done in
  round 0.
- **Decision (the record):** `Panel.stop_now`, the one method behind the Stop button, Escape, the orb's Stop box, a
  stop said while a hands-free command runs and `voice-os stop`, writes through `_life` (the start log: stderr,
  `state/logs/panel.log` when started from the menu) first `stop requested; running: <kinds>` or `stop requested;
  nothing was running`, then after `Actor.halt` `stopped: <kinds that ended>` and `not stopped yet: <kinds that did
  not>`. Kinds (`panel.stop_targets`): a command (the window's worker is alive), dictation, a waiting question,
  N coding-agent jobs; never a heard word or a name, as the start log never holds heard words. A command still ending
  (its worker says "Stopped." or reaches its next token check) is followed by the 0.7 s timer (`Panel._watch_stop` in
  `_follow`): `stopped: a command, <s> s after the stop request` once it ended (its worker is no longer alive, or a
  later turn holds the window's token), or once `not stopped 5 s after the stop request: a command`
  (`STOP_LATE_SECONDS`). A halt that raises is written `stop failed part way: <error>` and raised as before.
- **Limit:** a helper process a finished step left running is ended by Stop (its token tracks it) but not named;
  helpers of a running step are part of "a command". The record reports; what Stop does is unchanged.
- **Alternatives:** an audit record per Stop (the audit file is the effects' record, and its pins count the records a
  Stop may write: `tests/test_approvals.py` asserts none for a dropped plan); a timer thread per Stop to see the
  command end (the follow timer already runs every 0.7 s; no new thread); the command's own `finally` writing the end
  (four worker paths: the held button, hands-free, the draft insert and schedules).
- **The eight cases, each driven through `Panel.stop_now` with the real `Actor.halt` on the window stand-in, and in
  each a program the person started (a sleeper never tracked) still runs afterwards**
  (`tests/test_stop_anywhere.py::OwnerStopCaseTests`, new), with the existing tests of each:
  1. Idle, a safe no-op: `::test_stop_while_idle_is_a_safe_no_op` (no audit record, "nothing was running"); existing
     `tests/test_m4.py::GateTests::test_stop_still_cancels_when_not_drafting`.
  2. A step executes, the task is cancelled: `::test_stop_while_a_step_runs_cancels_it_ends_its_helper_and_says_when_it_ended`;
     existing `tests/test_stop_anywhere.py::StopCommandTests::test_a_stop_request_ends_the_step_and_its_helpers`,
     `tests/test_step_tokens.py::ChildTokenTests::test_stop_cancels_every_child_and_ends_each_childs_helper`,
     `tests/test_benchmark.py::SuiteTests::test_stop_ends_the_step_and_its_effects_within_half_a_second`.
  3. A browser operation, only the assistant's own action stops:
     `::test_stop_during_a_browser_operation_ends_only_voice_os_s_own_action` (the person's Firefox process and window
     stay, the operation's helper ends, nothing is typed after Stop); existing
     `tests/test_m1.py::ActorTests::test_stop_during_launch_does_not_focus`,
     `tests/test_form_submit.py::SubmitOutcomeTests::test_stop_while_the_form_is_read_for_the_press_presses_nothing`,
     `tests/test_clicks.py::ClickTests::test_stop_before_the_click_means_no_click`,
     `tests/test_cross_safety.py::CancellationAcrossApprovalAndWindowChange::test_stop_after_a_window_change_runs_nothing_ends_no_app_and_claims_no_success`.
  4. Dictation, dictation ends: `::test_stop_during_dictation_ends_it`; existing
     `tests/test_reliability.py::StopTests::test_the_stop_button_reset_ends_field_dictation_too`,
     `tests/test_m4.py::GateTests::test_global_stop_ends_drafting`.
  5. A question waits, it is cancelled and a later "approve" runs nothing:
     `::test_stop_while_a_question_waits_cancels_it_and_a_later_approve_runs_nothing`; existing
     `tests/test_approvals.py::ActorTests::test_stop_drops_a_waiting_plan_so_a_later_approve_runs_nothing`,
     `tests/test_reliability.py::StopTests::test_stop_drops_a_waiting_submit_and_ends_dictation`.
  6. After completion, nothing changes: `::test_stop_after_completion_changes_nothing` (the saved file and the audit
     file unchanged); existing `tests/test_step_tokens.py::ChildTokenTests::test_stop_ends_a_helper_a_finished_step_left_running`
     (the one thing a Stop after completion still ends: a helper Voice OS started).
  7. Twice, the same result: `::test_stop_twice_gives_the_same_result` (same lamp, one "stopped: a command", a third
     Stop "nothing was running"); existing
     `tests/test_step_tokens.py::ChildTokenTests::test_a_repeated_stop_signals_nothing_again_even_after_the_helper_exited`.
  8. A step failing, a clean state afterwards: `::test_stop_while_a_step_is_failing_leaves_a_clean_state` (nothing
     runs or waits, not paused, no dictation, the next command works); existing
     `tests/test_contracts.py::StepOutcomeTests::test_a_timed_out_step_stops_the_run_and_is_not_repeated`.
  The real hands-free path (the coordinator's answer 1): the reviewer's probe SpokenStopRealActProbe, adopted as
  `tests/test_stop_anywhere.py::SpokenStopTests::
  test_a_spoken_stop_ends_a_command_of_the_window_s_own_turn_and_other_words_reach_nothing` (the window's real
  `_hands_free_act`, `_stop_ready` and `_stop_heard`). The `voice-os stop` path of cases 2 and 7:
  `StopCommandTests::test_a_stop_request_ends_the_step_and_its_helpers`, `::test_the_request_file_is_private_and_removed_once_taken` (two requests, one Stop each).
  No process Voice OS did not start is signalled: every case above, and
  `tests/test_procctl.py::RefusalTests::test_the_app_voice_os_runs_inside_is_never_stopped`,
  `tests/test_step_tokens.py::TaskTimeoutTests::test_a_timeout_after_a_launch_and_a_stop_leave_the_launched_program_running`.

## S9. `voice-os stop` says "Stopped." only when the window answered that its Stop was done (finding C3 of review r1, and items 5 and 7 of the coordinator's answer 1)

- **Old behaviour (round 0):** the command printed "Stopped." and exited 0 as soon as the window removed its request,
  even when the window's Stop then raised; the request was written by `lifecycle.ask_running_window`
  (`O_CREAT|O_TRUNC`, which follows a link planted at `state/stop.request` and truncates what is there).
- **New behaviour:** the command writes its request as a new file of its own: `O_CREAT|O_EXCL|O_NOFOLLOW`, mode 600,
  holding a random token (`secrets.token_hex(8)`); a file or a link already there is left as it is, and the command
  says "A stop request is already waiting ..." (exit 1). The window takes the request (`panel.take_stop_request`:
  read without following a link, then removed; one it cannot read still asks for a Stop, which can only stop), runs
  `stop_now`, and answers in `state/stop.done` (`panel.answer_stop`: a new private file put in place by a rename, so a
  link there is replaced, never followed): "stopped" once nothing the Stop found is left (at once, or when the 0.7 s
  timer sees the command end, `_watch_stop`), "not-stopped <what>" when a command has not ended `STOP_LATE_SECONDS`
  after the Stop (or something else the Stop found is left), "failed <error>" when `stop_now` raised. The command waits
  for the answer to its own token up to `STOP_LATE_SECONDS` + 2 s: "Stopped." and exit 0 only for "stopped"; the
  failure ("Voice OS took the stop request, but its Stop failed: ..."), the command not ended ("... but a command had
  not ended 5 seconds later.") or no answer ("... but did not say whether it stopped.") on stderr, exit 1. Not taken
  within 2 s: the command removes its own request, "Voice OS is not running, so nothing was stopped.", exit 1, as
  before. `Panel._follow` catches an exception from that `stop_now` (logged `stop: <error>`, and by `stop_now` as
  `stop failed part way`), so the rest of the tick still runs. The show-details request (`ask_running_window`) is
  left alone: it is not the same helper any more.
- **Only stops:** unchanged: the window maps a request to `stop_now` and nothing else, whatever the file holds.
- **Alternatives:** print only "the request was taken" (the first fix of this round; the coordinator asked for the
  outcome); a socket the command waits on (a listener in the window for one line).
- **Regression tests:** `tests/test_stop_anywhere.py::StopCommandTests::
  test_a_failed_stop_is_said_exits_1_and_the_timer_tick_goes_on`,
  `::test_stopped_is_said_only_once_a_command_still_ending_has_ended`,
  `::test_the_request_is_never_written_through_a_link_or_over_a_file_it_did_not_make`; the four tests of S2 keep
  their assertions ("Stopped." with exit 0 when the window's Stop was done; exit 1 and nothing changed with none
  running; 700 folder, 600 file, removed once taken).

## S10. Every stop word is heard while a hands-free command runs (finding C2 of review r1)

- **Found:** the loop decoded with the paused grammar (`parse.PAUSED_PHRASES`), which has stop, stop layla, layla
  stop and cancel only: "cancel everything", "cancel layla", "stop listening", "stop dictation" and "stop writing",
  stop words `Gate.admit` takes and the guide lists, were not heard while a command ran.
- **Decision:** a grammar of its own, `decode_hold(..., "stops")`: `handsfree.stop_phrases()` (every `_STOP` phrase,
  alone or after her name) plus `[unk]`, one pass, nothing logged; only a whole phrase counts. Every word is already in
  the command grammar, whose words the vocabulary test checks against the small model
  (`tests/test_voice_regression.py::GrammarTests`). What is recorded and when is unchanged (decision S4); only which
  stop words are recognised widens, and each one can only stop.
- **Regression test:** `tests/test_stop_anywhere.py::SpokenStopTests::test_every_stop_word_is_heard_while_a_command_runs`
  (a recognizer that hears a phrase only when it is in the grammar it is given); the pin in
  `::test_the_lamp_and_the_orb_say_the_microphone_is_on_meanwhile` now names the "stops" decoding.

## S11. Voice OS's own clicks never land on the orb's Stop box: the orb steps aside (finding S2 of review r1, decided in the coordinator's answer 1)

- **Found:** while Voice OS works the orb's input shape is its Stop box (S3), so a click Voice OS sends by xdotool on
  a point under that box reached the orb, which drops XTEST presses: the window under it did not get the click, and
  the step could report a click that never reached its target.
- **Decision:** for each pointer action of Voice OS's own that presses a button or rests the pointer on a point
  (`Desktop.click`, and through it `click_word`; `point`, `press_button`, `wheel`, `scroll`) the orb steps aside:
  `OrbWindow.aside()` empties its input shape on the GTK thread, with a round trip to the X server
  (`Gdk.Display.sync`) before the action runs, and puts it back when the action is over (nested actions: after the
  last). The window wraps its own `Desktop` instance's methods (`panel.keep_clicks_off_the_orb`, called in
  `Panel.__init__` once the orb exists); `desktop.py` is not changed, and the effect guard still sees each primitive
  (`require` runs inside the real method). If the GTK thread has not stepped aside within `orb.ASIDE_WAIT` (1 s), the
  action is not made and `orb.OrbInTheWay` is raised, so the step fails instead of reporting a click the box could
  have taken; the late GTK call then changes nothing. An XTEST press on the orb still does nothing (it never stops
  the task).
- **Limit:** a real click of the person's on the Stop box during Voice OS's own action (a fraction of a second) goes
  to the window under it; said in `docs/USER_GUIDE.md` §4. Pointer actions not made through the window's `Desktop`
  (AT-SPI presses, which send no pointer event) are not affected by the orb.
- **Alternatives:** refuse a Voice OS click whose point falls inside the orb's box (the point is in window
  coordinates, the box on the screen, and the orb moves; refusing would fail real steps for a window under it); stop
  only on a click that is not XTEST (already so: it does not deliver the click to the window under the orb).
- **Regression tests:** `tests/test_orb.py::WindowTests::test_the_orb_steps_aside_for_voice_os_s_own_pointer_actions`,
  `tests/test_stop_anywhere.py::OwnClickTests::test_voice_os_s_pointer_actions_run_with_the_orb_aside`,
  `::test_a_click_the_orb_could_take_is_refused_not_reported`.

## S12. Stop first, records last, and no record can stop a Stop (finding R1 of review r2, the coordinator's answer 2)

- **Found:** round 1 (C1) put the "stop requested" start-log line first in `Panel.stop_now`, before the token was
  cancelled and before `Actor.halt`. In a menu start stderr is `state/logs/panel.log`, on the state folder's disk:
  with that disk full the write raised OSError and the Stop ended with nothing cancelled, on every path (the button,
  Escape, the orb's box, a spoken stop, `voice-os stop`). `_follow`'s own error lines raised the same way, so GLib
  dropped the 0.7 s timer and later stop requests were never taken.
- **Decision:** `stop_now` reads what is running (memory only; a failure to read it gives "nothing"), then cancels
  the token and runs `Actor.halt`, and writes its lines after that. Every start-log line goes through `_logged`,
  which loses a line it cannot write (OSError, a closed stream) instead of raising: `_life`, `_follow`'s two error
  lines and `answer_stop`'s. The order and wording of the lines are unchanged.
- **Alternatives:** keep the line first and catch only there (the other lines on the same path would still raise);
  write the log elsewhere (another file on the same disk fails the same way).
- **Regression tests:** `tests/test_stop_anywhere.py::FullDiskStopTests::
  test_stop_with_its_log_on_a_full_disk_still_cancels_the_step_and_ends_its_helper` (the reviewer's probe, stderr on
  `/dev/full`), `::test_voice_os_stop_on_a_full_disk_is_taken_and_the_timer_goes_on`.

## S13. One job's failure never keeps Stop from the next job, and the job log cannot raise (finding R2 of review r2)

- **Found:** `Board._cancel` caught a failed save and printed one line to stderr; with stderr on the full disk that
  print raised out of `_cancel`, `Board.stop_all`'s loop ended after the first job, and the next job was never
  signalled. The watcher's `_finish`, which `_cancel` also calls for an adopted job, died on the same print.
- **Decision:** the job log's lines go through `agentjobs._said`, which loses a line it cannot write. `Board.stop_all`
  tries every job: a job whose cancel fails with OSError (the system: a disk, /proc) is said in one line ("agentjobs:
  could not stop job <id>: <error>") and Stop goes on and says Stopped; any other error is raised once every job was
  tried, so an error of the program is never hidden.
- **Regression tests:** `tests/test_agentjobs.py::CancelTests::
  test_stop_on_a_full_disk_with_the_error_log_on_it_ends_every_running_job` (the reviewer's probe, and no watcher
  thread dies), `::test_one_job_stop_could_not_end_does_not_keep_stop_from_the_next`.

## S14. "stop writing" and "stop dictation" said while a dictated chunk is typed end only the dictation (finding R3 of review r2, decided in the coordinator's answer 2)

- **Old behaviour (since round 1, C2):** in hands-free mode, every stop word heard while a command ran called the
  full Stop. A dictated chunk is a command, so "stop writing" said while it was typed ended coding-agent jobs, the
  autopilot's plan and waiting questions too, against the guide ("end only the dictation").
- **New behaviour:** while dictation is on, "stop writing" and "stop dictation" (alone or after her name) heard while
  a chunk is typed cancel that chunk's token only; once the chunk is over the loop acts on the words as a command of
  their own (the window's turn, `Panel._hands_free_act`), so the actor's own path ends the dictation ("Dictation
  stopped."). The other stop words ("stop", "cancel", "stop listening", …) still run the full Stop. Nothing is
  recorded that was not before, and the words can only stop.
- **Alternatives:** leave those words out of the grammar while dictating (the person's documented words would then
  be dropped while a chunk is typed); pass the phrase to `on_stop` (a change of the window's callback for one case).
- **Regression tests:** `tests/test_stop_anywhere.py::StopWritingWhileDictatingTests::
  test_stop_writing_said_while_a_chunk_is_typed_ends_only_the_dictation` (four phrasings),
  `::test_a_plain_stop_said_while_a_chunk_is_typed_still_runs_the_full_stop` (four stop words). Guide: section 4,
  "Two exceptions".

## S15. One answer file per `voice-os stop` request (finding R4 of review r2)

- **Found:** the window answered every waiting request in the one file `state/stop.done` (decision S9), so a second
  answer could replace a first that its command had not read yet; that command then said it had no answer (exit 1).
- **Decision:** the answer to request `<token>` is `state/stop.done.<token>` (the token is hex, checked when the
  request is taken), written as before (a new private file put in place by a rename) and removed once read.
- **Regression test:** `tests/test_stop_anywhere.py::StopAnswerTests::test_two_waiting_stop_commands_each_read_their_own_answer`.
- **R5 of review r2** (the person's click on the Stop box during Voice OS's own pointer action goes to the window
  under it) is the documented limit of decision S11; the guide's sentence is kept.
