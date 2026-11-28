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
