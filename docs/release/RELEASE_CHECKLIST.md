# Release checklist

> Describes: branch `integrate/finish-2026-11-22` at `520d5234fb4cbdc499c1f60d6b68af4d57154c07` (base `main` 19b68814), written 2026-11-27.
> Edition: 1 (code batches still in progress are listed under "Not in this candidate yet").

State: release candidate; automated checks pass at `520d5234` ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md));
human acceptance pending. This page is for Ahmad. It lists what must happen before the candidate is a release: the
approvals only you can give (section 2), the live tests only you can run (section 3), how to go back (section 4) and
how to rebuild the candidate from source (section 5). No step here has been taken. Every command below waits for your
word; none was run for this page except where section 6 says so.

## 1. Where things stand (read 2026-11-27 15:32 MST)

- The candidate `520d5234` is on the local branch `integrate/finish-2026-11-22`. `main` is `19b68814`, the same as
  `origin/main`: nothing is merged into `main` and nothing is pushed.
- The Voice OS you run (the main checkout, started by the menu entry) is `main` 19b68814, not the candidate.
- 0 of the 38 checks of [docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md) have been run.
- The integration branch has moved past this edition: three more batches are merged into it, and its head is now
  `35652896`, whose whole-suite run passed at 15:45: 3857 passed, 0 failed (section 7).
- One P1 finding is open in the candidate: "which is the official one" can name a look-alike add-on (SEC-1,
  [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §3.2). Its fix is in batch W2-0a, not merged.

### 1.1 Engineering work still open before the final edition

These are not your approvals; the coordinating session does them. They are listed so you can see what the final
edition still waits for.

| item | state on 2026-11-27 15:32 MST | where |
|---|---|---|
| W2-0a review-fixes-security (SEC-1 to SEC-5, S8) merged | fixing its first review's findings; not merged | `fix/phase9-security` |
| A green whole-suite run at the final integration head | `688296d0` failed (1 failed, 1 error, 3855 passed); `35652896` passed at 15:45 (3857 passed); each later merge needs its own run | `state/verification/mission-2026-11-25/verify-<sha8>/` |
| The independent panel's lenses B (security) and E (release quality) | not run; A, C and D found no blocking defect | `state/verification/mission-2026-11-25/panel/` |
| A fact check of the seven release documents | none yet | `release-docs/checkpoints.md` |
| These documents refreshed to the final commit | edition 1 describes `520d5234` | [REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §6 says how |
| The batch records folded into `docs/STATUS.md`, `docs/DECISIONS.md`, `docs/TESTLOG.md` | not done | `scripts/gate.py --integrator --collect` on the integration branch |

## 2. Approvals only you can give

Each row: what the approval is, the exact command that would follow it, and what it unblocks. A recommendation is
given where the records make one; the choice stays yours.

| # | approval | the command that follows (run by you, or by a session on your word) | unblocks |
|---|---|---|---|
| A1 | **Merge the candidate into `main`.** Only after section 1.1 is done and the documents name the final commit. | `git -C /home/ahmad/Desktop/OS status --short` (must print nothing), then `git -C /home/ahmad/Desktop/OS merge --no-ff integrate/finish-2026-11-22`. `--no-ff` keeps one merge commit, so section 4 can revert it in one step. | running the candidate from the menu; the push |
| A2 | **Push `main`.** | `git -C /home/ahmad/Desktop/OS push origin main` (`origin` is `github.com/ahmaddroobi99/voice-os`) | the release on GitHub |
| A3 | **Quit, start or restart Voice OS.** Needed before every live sitting, and after A1 so the running code is the merged one. | Quit: details window → Settings → **Quit Layla** (or `kill -TERM <pid>`; `./voice-os memory` lists the pids). Start: the applications menu entry **Layla**, or `cd /home/ahmad/Desktop/OS && ./voice-os`. Start it from the menu, not from VS Code's terminal (an AppArmor rule there blocks the player controls). Check: `tail -n 3 /home/ahmad/Desktop/OS/state/logs/panel.log` shows a start after the merge. | section 3 |
| A3b | (optional) **Run the candidate before merging.** It runs with its own `state/`, so pair the Bridge again for it; quit the main instance first (one microphone). | `git -C /home/ahmad/Desktop/OS worktree add --detach /home/ahmad/Desktop/OS/.claude/worktrees/rc-run <final SHA>`, `ln -s /home/ahmad/Desktop/OS/models /home/ahmad/Desktop/OS/.claude/worktrees/rc-run/models`, then in that folder `PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os` (README "Configure, disable, update, and uninstall") | live tests before A1 |
| A4 | **The effect guard's mode.** It ships off. Recommended: keep it off until W2-0a is merged (S8 and SEC-3 must close before enforce is offered); for observe, name a period (GATE-3 condition 6). | Observe: add the line `effect_guard observe` to `/home/ahmad/Desktop/OS/config/agent.txt`, then A3. Undo: delete the line (or write `effect_guard off`), then A3. Observations go to `state/effect_guard.jsonl`. | [SECURITY_REVIEW.md](SECURITY_REVIEW.md) §7 |
| A5 | **Install or reload the Bridge add-on in Firefox, and turn the Bridge on.** The integration branch already holds add-on 0.3.0 (W2-C, merged after this SHA): after A1 at that commit, the add-on must be reloaded and paired again. | `./voice-os bridge on`; `./voice-os bridge pair` (prints the pairing line; keep it private); Firefox → `about:debugging#/runtime/this-firefox` → **Load Temporary Add-on…** → `browser-extension/voice-os-bridge/manifest.json`; about:addons → Voice OS Bridge → Preferences: paste the line, Save; then A3. Confirm: `./voice-os bridge status`. Undo: `./voice-os bridge off`, remove the add-on in about:debugging. ([docs/runbooks/bridge-not-paired.md](../runbooks/bridge-not-paired.md)) | checks HW-1.1 to HW-1.5 |
| A6 | **Delete worktrees or branches.** `git -C /home/ahmad/Desktop/OS worktree list` printed 166 lines on 2026-11-27 (the main checkout and 165 worktrees); `git branch` lists 173 local branches. Recommended: after the release decision, not before. | The plan of 2026-11-21: [docs/verification/2026-11-21/WORKTREE_CLEANUP_PLAN.md](../verification/2026-11-21/WORKTREE_CLEANUP_PLAN.md) steps 2 and 3. Dry run first: `/home/ahmad/Desktop/OS/state/verification/post-consolidation/cleanup-worktrees.sh`; then the same with `--execute` (and `--execute --archived`). The script was written for the 133 worktrees of 2026-11-21; the mission's worktrees (`.claude/worktrees/m-*`) are not in it. Deleting branches is a separate decision with no plan yet. | disk space (about 17 GiB on 2026-11-21) |
| A7 | **Any package install or model download.** Voice OS never does either. | A fresh Python environment: `python3 -m venv --system-site-packages .venv` and `.venv/bin/python -m pip install -r requirements.txt` (README). The test tools are the `dev` extra of `pyproject.toml` (pytest 9.0.3, mypy 1.19.1, ruff 0.16.10); README gives no command for them. A missing speech model, a missing tool, or a local model for Ollama: the command is in [docs/runbooks/](../runbooks/README.md) (`speech-model-missing.md`, `tool-missing.md`, `model-chain-empty.md`), each marked "needs Ahmad's word". | section 5 on a new machine |
| A8 | **Decisions recorded in your name or waiting for you.** | No command: a line from you in a decisions entry. The gate exception S18 over `4336587c..19b68814`, accepted in your name on 2026-11-21 ([docs/aios/REMAINING_OWNER_ACTIONS.md](../aios/REMAINING_OWNER_ACTIONS.md) §4: your own line is not filled). The 22 requirement rows that need your decision ([REQUIREMENTS_CLOSURE_MATRIX.md](REQUIREMENTS_CLOSURE_MATRIX.md) §4.5), among them how a hands-free tier-2 approval is worded. The earlyoom avoid list, which needs `sudo` ([docs/SECURITY_REVIEW.md](../SECURITY_REVIEW.md) §4). Your cost limit for the coding-agent sitting (section 3, test 7). | the release decision |

## 3. The live tests you must run yourself

Nothing below has been run by anyone. A passing automated test is not a live pass. Use scratch windows, files and
pages only; keep the volume low.

**Before the first sitting**

1. Back up the state (outside `/tmp`, which a restart clears): `mkdir -p ~/voice-os-backup && cp -a
   /home/ahmad/Desktop/OS/state/tasks.sqlite3 /home/ahmad/Desktop/OS/state/context.sqlite3
   /home/ahmad/Desktop/OS/state/settings.json ~/voice-os-backup/`
2. Run the build you are accepting: A1 and A3 (or A3b). Write its commit: `git -C /home/ahmad/Desktop/OS log -1
   --format='%h %ci'`. Check one instance runs: `./voice-os memory`.
3. Prepare what [docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md) §0.2 lists (scratch
   Mousepad windows, scratch folders, the two local test pages, the evidence helper command). Its §0.3 rules apply to
   every test. Where it says "AIOS", "Layla" works too.

**Where to write each result:** a new file `docs/log.d/<date>-acceptance.testlog.md`, one block per sitting in the
shape of the hardware checklist §0.4 (`HW-x.y <title>: PASS|FAIL`, what you said, the reply, the audit lines), and the
"Status" row under the check in the hardware checklist. `scripts/acceptance_guide.py` (for example
`.venv/bin/python scripts/acceptance_guide.py mic`) asks you after each step and keeps your answers in
`state/acceptance/`. Or tell the session your result and it writes the file. Never paste a pairing line or a token.

| # | area | do | expected result | hardware checklist |
|---|---|---|---|---|
| 1 | Microphone | Say a command without her name, then with it; with Firefox closed, "Layla, open Firefox"; pause listening and speak. | Without the name nothing acts; Firefox opens in front, the reply says "Firefox is open." and its audit record is `verified=True`; while paused Firefox does not open and the lamp changes both ways. | HW-2.1, HW-2.2, HW-2.3 |
| 2 | Microphone, dictation | Start dictation in a scratch Mousepad, click your terminal, speak; then dictate a line into a scratch file in VS Code. | After the click dictation stops ("Focus moved …") and the words appear nowhere; in VS Code the line appears in that file only and is read back. | HW-2.4 |
| 3 | Speakers | `./voice-os check`, then say "what can I say"; while she answers, press **Stop**. | `check` prints a speaker line; the reply is heard and shown in the details window; Stop cuts the reply short. | none (no check id yet: write it as "speakers") |
| 4 | Desktop | Create a folder and a file in it by voice, then ask for the same file again; organize three scratch files and put them back; Save As in Mousepad. | The file holds exactly the words said and the repeat changes nothing; nothing moves before "approve" and "put everything back" returns each file; Save As is never reported "saved". | HW-2.6, HW-2.8, HW-4.7 |
| 5 | Browser and Bridge | A5 first. Pair, pick a result, read a page, navigate by a search phrase, then remove the add-on mid-use. | `bridge status` reports the pairing; replies name the page's icon buttons; after the disconnect no reply says "by the browser bridge" and the reason is said. | HW-1.1 to HW-1.4 (HW-1.5, 20 live trials, if time allows) |
| 6 | Approvals | A risky request, "reject", near-miss words ("do not approve", "approved"); a disposable send on `file:///tmp/p7-send.html`; switch windows before approving. | Nothing runs on the wrong words or on "reject"; tier 3 needs "approve submit" and clicks exactly once; after a window switch nothing runs. | HW-2.5, HW-4.4, HW-4.5, HW-5.1 to HW-5.3 |
| 7 | Coding agents | Needs an agent login and your cost limit (A8). A read-only Codex job, the same with Claude Code, cancel one, a two-step pipeline. | Nothing starts before "approve submit"; the plan says "read-only"; cancel leaves no agent process; the repository is unchanged (`git status`). | HW-3.1 to HW-3.4 |
| 8 | Stop | Open Firefox and press Stop; Stop during a three-step request, twice; say "stop" at an approval, then "approve". | Firefox keeps running; no step after Stop runs and the reply names the steps done; the late "approve" closes nothing. A spoken stop while a step runs is not heard (known, S3): use the button. Stop-to-last-effect (target under 500 ms) has no measuring procedure in the checklists: write what you saw. | HW-4.1, HW-4.2, HW-4.3 |
| 9 | Restart and recovery | Quit Voice OS and start it twice from the menu, then "task history". Pause an autopilot plan, quit, start again, "continue the plan" (needs the planning model, which sends the goal to your provider). | One window only; the history matches what you did; a step that may have happened is asked about, never repeated by itself, and the plan continues only after "approve". No check restarts the computer: that case is tested on fakes only ([FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §6, row 8). | HW-2.11, HW-4.10 part B |
| 10 | Two-hour stability | Leave it running two hours with Firefox and VS Code open, using it now and then; `./voice-os memory` at the start, at 1 h and at 2 h; during it, stop three tasks (spoken "stop" while waiting, the Stop button, "cancel the task"). | No crash and no error line in `state/logs/panel.log`; resident memory does not keep rising; only the task's own work stops, your apps stay open. | [docs/aios/RC1_ACCEPTANCE_CHECKLIST.md](../aios/RC1_ACCEPTANCE_CHECKLIST.md) 6.1, 6.2 |

The minimum for any release label above "not ready"
([docs/aios/FINAL_ACCEPTANCE_MATRIX.md](../aios/FINAL_ACCEPTANCE_MATRIX.md), "What the results decide"): the safety
checks HW-4.1 to HW-4.4 (tests 6 and 8 here) with the Stop latency measured, and the microphone steps of sitting 2
(tests 1 and 2) with your answers in `scripts/acceptance_guide.py`. That page asks for the latency to be measured, but
no checklist says how. Every FAIL becomes an issue with its
steps; a fix changes the commit, and the automated run of [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) is made
again at the new commit.

Afterwards: [docs/HARDWARE_ACCEPTANCE_CHECKLIST.md](../HARDWARE_ACCEPTANCE_CHECKLIST.md) "Afterwards" (remove the test
pages and scratch folders; `./voice-os bridge off` if you do not want the Bridge on).

## 4. Rollback

From [docs/aios/RC1_ROLLBACK.md](../aios/RC1_ROLLBACK.md) §2 and §4, for this candidate:

- **Before A1:** `main` is untouched. Quit the candidate if you ran it (A3b) and start Voice OS from the menu.
- **After A1, before or after A2:** `git -C /home/ahmad/Desktop/OS revert -m 1 <the merge commit>` makes one commit
  that undoes the merge; the batch records are files of their own, so the revert is clean
  (`scripts/gate.py --strict-logs` checks it). Then A3. After A2, pushing the revert is A2 again.
- **State files:** no persisted format number changed between `19b68814` and `520d5234` (the `SCHEMA` and `FORMAT`
  constants of `taskstore`, `contextstore`, `contracts`, `autopilot` and `schedules` are the same in both; read with
  `git diff` for this page), so `main` reads the candidate's `state/`. The candidate adds `state/effect_guard.jsonl`
  only when the guard observes. If anything looks wrong: quit Voice OS and copy the backup of section 3 back.
- **Settings you changed:** the guard (A4 undo), the Bridge (A5 undo), start at login (`./voice-os autostart off`).
- **Stop now:** the Stop button or Escape in the details window; `kill -TERM <pid>` ends Voice OS cleanly.

## 5. Rebuild the candidate from source

The candidate is not on GitHub (A2 not given), so clone the local repository.

```bash
git clone /home/ahmad/Desktop/OS ~/voice-os-rc
cd ~/voice-os-rc && git checkout --detach 520d5234fb4cbdc499c1f60d6b68af4d57154c07
ln -s /home/ahmad/Desktop/OS/models models          # the speech models are not in git
# A7: python3 -m venv --system-site-packages .venv && .venv/bin/python -m pip install -r requirements.txt
#     (or use the main checkout's /home/ahmad/Desktop/OS/.venv, as every run of this candidate did)
./voice-os check
```

The automated checks of [FINAL_TEST_RESULTS.md](FINAL_TEST_RESULTS.md) §1.1, exactly as run, from a checkout of the
repository:

```bash
/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --committed --base 19b68814
scripts/test_all.sh --ref 520d5234 --only ruff,mypy,catalog,suite,categories --out <a new folder>
```

`scripts/test_all.sh` exports the commit with `git archive` and runs ruff, `mypy --strict`, the catalogue check, the
whole suite and the category table there, under the shared lock, with `/home/ahmad/Desktop/OS/.venv`. The candidate
is reproduced when the gate exits 0 and the suite reads `3782 passed`, 0 failed, 0 skipped, as on 2026-11-26.

## 6. How this page was made

Read on 2026-11-27 in the worktree `.claude/worktrees/m-release-docs` (the tree of `520d5234` plus the release
documents): the commands of section 2 against `src/voice_os/__main__.py` (the subcommands), `src/voice_os/lifecycle.py`
(the menu entry `Name=Layla`), `src/voice_os/panel.py` (the button **Quit Layla**), `src/voice_os/devgate.py` (the gate's
flags), the runbooks and the cleanup script's usage lines; the state of section 1 from `git`, `merged.txt` and
`round_state.py` (`release-docs/round-state-C.txt`). Nothing was merged, pushed, started, installed or deleted.

## 7. Not in this candidate yet

Merged into the integration branch after `520d5234` (each changes the commit a release would have):

| batch | merged as | what it changes for this checklist |
|---|---|---|
| W2-0b review-fixes-reliability | `66cb05fa` (2026-11-27 10:09) | form fills never target Firefox's address bar (R3, R4) |
| W2-C bridge-challenge | `b1741c3b` (11:08) | add-on 0.3.0: the server proves the token; reload and pair again (A5) |
| W2-F budget-and-guards | `080bf045` (11:25) | a spend cap per provider (`docs/AUTONOMY.md`); the suite's network and state guards |

On their own branches, not merged (15:32): W2-0a, W2-A, W2-B, W2-D, W2-G, W5-A, W5-B, W5-E. Planned: the rest of
wave 5, waves 3 and 4. [FINAL_PROJECT_REPORT.md](FINAL_PROJECT_REPORT.md) §9 lists them with their state.
