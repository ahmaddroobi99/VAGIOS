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
