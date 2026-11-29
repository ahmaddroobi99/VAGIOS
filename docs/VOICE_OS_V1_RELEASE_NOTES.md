# Voice OS 1.0.0: notes for the release candidate

> **Superseded on 2026-11-28.** This document describes commit `4c8b5aa6` as certified on 2026-11-27 and is kept as the
> record of that certification. The current state of every requirement, the known limits and the release status are in
> [VOICE_OS_SYSTEM_SPECIFICATION.md](VOICE_OS_SYSTEM_SPECIFICATION.md) and
> [VOICE_OS_RELEASE_REPORT.md](VOICE_OS_RELEASE_REPORT.md).

Written 2026-11-27 23:02 MST for the owner's certification directive of 2026-11-27. Tested commit: `4c8b5aa66f3f7379f1c66cc94dc2e09751c581f9`
(local branch `integrate/finish-2026-11-22`, version 1.0.0). Release decision for that commit: **FAIL**
([VOICE_OS_RELEASE_CERTIFICATION.md](VOICE_OS_RELEASE_CERTIFICATION.md)).

The full history is [../CHANGELOG.md](../CHANGELOG.md), with the stored formats and their migrations under
"Upgrading". This page says what the candidate is, what it adds to `main`, and what is still outside it.

## Status

- **This is a candidate, not a release.** Its release decision is **FAIL**. Nothing is tagged, published, pushed or merged
  into `main`.
- Version 1.0.0 (`voice_os.__version__` and `pyproject.toml`).
- The candidate is the local branch `integrate/finish-2026-11-22` at `4c8b5aa6`, 102 commits ahead of `main` (`19b68814`).
  The checkout Voice OS is started from is on `main`, so the running product does not have these changes.
- Release-blocking defects in the candidate: **B1** Page text steers autopilot decisions and replans into commands and web searches nobody asked for; a project file's words leave the computer in a search address with no question, even with 'providers local'; **B2** With cloud_files no a project file's text still reaches the cloud model, and with cloud_files yes it goes without the promised approve: through command output.

## What the candidate adds to `main`

26 commits on the branch's first-parent line, newest first. The detail of each is in `docs/log.d/` and the changelog.

| Date | Commit | What |
|---|---|---|
| 2026-11-27 | `4c8b5aa6` | docs(release): the certification of e153b9ea is FAIL; the day's reports and records |
| 2026-11-27 | `e153b9ea` | merge: docs/first-run into the finish integration |
| 2026-11-27 | `35652896` | test(guards): the probe's socket fits any temp path; six order-dependent capabilities are never counted as run |
| 2026-11-27 | `688296d0` | docs(autonomy): the settings page describes the spend cap |
| 2026-11-27 | `080bf045` | merge: feat/budget-and-test-guards into the finish integration |
| 2026-11-27 | `8ae433ac` | docs(bridge): the runbook says what the add-on's state line means (add-on 0.3.0) |
| 2026-11-27 | `b1741c3b` | merge: feat/bridge-challenge into the finish integration |
| 2026-11-27 | `820742e3` | docs(changelog): the upgrade notes say what the log files really do (R8) |
| 2026-11-27 | `66cb05fa` | merge: fix/phase9-reliability into the finish integration |
| 2026-11-26 | `520d5234` | merge: fix/integration-green into the finish integration |
| 2026-11-25 | `1dccb53b` | merge: fix/test-host-memory into the finish integration |
| 2026-11-25 | `4354f779` | merge: feat/docs-and-release-hygiene into the finish integration |
| 2026-11-25 | `6a0f4532` | merge: chore/gate-claude-trailers (its test log's gate row) into the finish integration |
| 2026-11-25 | `4fe4014d` | merge: chore/gate-claude-trailers (918741f0) into the finish integration |
| 2026-11-25 | `9984cfe6` | merge: feat/addon-store-choices into the finish integration |
| 2026-11-25 | `87d349e3` | merge: feat/startup-check-and-speech-health into the finish integration |
| 2026-11-25 | `59ef0bed` | merge: feat/developer-answers into the finish integration |
| 2026-11-23 | `9f53bcfe` | merge: feat/dictation-and-listening-coverage into the finish integration |
| 2026-11-23 | `2bd73294` | merge: fix/ws-defects (D1-D3, O-4, O-7) into the finish integration |
| 2026-11-23 | `2e72f367` | merge: feat/aios-guard (GATE-3 A9) into the finish integration |
| 2026-11-23 | `43ca981b` | merge: feat/form-review-and-checks into the finish integration |
| 2026-11-22 | `fef6b137` | merge: docs/requirements-final into the finish integration |
| 2026-11-22 | `250b2449` | merge: docs/final-aios into the finish integration |
| 2026-11-22 | `c0a9aeaa` | merge: test/ws-gap-coverage into the finish integration |
| 2026-11-22 | `ff150957` | merge: feat/aios-guard into the finish integration |
| 2026-11-22 | `8f868b0b` | merge: chore/finish-2026-11-21 into the finish integration |

## Merged on 2026-11-27, each after an independent review

- **Reliability fixes** (`66cb05fa`). The browser's own bars are never taken for a field of a page's form, and the page is
  read before them. The search for untested files is bounded and can be stopped. Listing the microphones has a
  5-second limit.
- **The Bridge proves its pairing token** (`b1741c3b`). The Firefox add-on, now 0.3.0, asks Voice OS to prove that it
  holds the pairing token before it sends anything. The Bridge server takes at most 32 connections at once.
- **Spend cap and test guards** (`080bf045`). A daily spend cap per cloud provider, off until a line is added. A broken
  HTTP answer from a model is caught where the answer is read. The test suite now fails a test that opens a
  connection to another computer or changes `state/`, and a list pins the capabilities that no test on fakes runs.
- **First-run documents** (`e153b9ea`). The README has an ordered procedure, "From a clean checkout to a running Layla".
  The user guide's status section and the names of the menu entry and the Quit control match the product.
  [KNOWN_LIMITS.md](KNOWN_LIMITS.md) names the everyday requests that have no capability.

The items of each batch, with their commits, tests and reviews, are in `VOICE_OS_CONTINUATION_REPORT.md` at the
repository root.

## Before you try the candidate

- **Quit the running Voice OS first** (Settings → **Quit Layla**): only one should hold the microphone.
- **How to run it.** The candidate is a local branch. Either the branch is checked out or merged in the main
  checkout, which is the owner's decision, or it runs from its worktree. The worktree has no `.venv` of its own, so
  `./voice-os` refuses there. From the worktree's folder the form is
  `PYTHONPATH=src /home/ahmad/Desktop/OS/.venv/bin/python -m voice_os`, the one
  [HARDWARE_ACCEPTANCE_CHECKLIST.md](HARDWARE_ACCEPTANCE_CHECKLIST.md) gives for a checkout that is not the main one.
- **Run from the worktree, it has its own `state/` folder**: its own lock, audit log, settings and Bridge token.
  Nothing of the main checkout's state is seen or migrated, and the Bridge has to be turned on and paired again
  there (`bridge on`, `bridge pair`).
- **Stored formats.** From `main` no stored format changes: the task store, the context store, the action specs
  and the autopilot file have the same format numbers in both. The changelog's "Upgrading" section covers older
  checkouts. Copy `state/` aside anyway before the first start in the main checkout. (That section calls the
  control "Quit Voice OS"; on the screen it is **Quit Layla**.)
- **The Bridge add-on is 0.3.0 in the candidate and 0.2.2 in `main`.** The new one makes Voice OS prove that it
  holds the pairing token before it sends anything, and it refuses a Voice OS from before that check. So load it
  after the candidate runs, from the candidate's folder: `about:debugging` → Load Temporary Add-on… →
  `browser-extension/voice-os-bridge/manifest.json` of the candidate. A **Reload** of an add-on that was loaded
  from the main checkout gives 0.2.2 again. The runbook says a Reload keeps the pairing line; what the add-on's
  state line means is in [runbooks/bridge-not-paired.md](runbooks/bridge-not-paired.md).
- A new setting, `spend_cap <provider> <amount>`, caps what a cloud provider may cost in a day
  ([AUTONOMY.md](AUTONOMY.md)). Nothing changes until such a line is added to `config/agent.txt`.

## Built or started, and not in the candidate

None of this is in the tested commit. Five batches have commits on local branches. Two exist only as uncommitted
files in their worktrees (untrusted-steps, private-fields), and stop-anywhere has no branch yet.

| Batch | Branch | Stage when the run stopped | Commits | Uncommitted files |
|---|---|---|---:|---:|
| W5-S untrusted-steps | `authz/untrusted-steps` | implement | 0 | 9 |
| W2-0a review-fixes-security | `fix/phase9-security` | review, round 2 | 13 | 0 |
| W2-A confirm-forgets | `authz/confirm-forgets` | fix, round 1 | 8 | 5 |
| W2-G task-history | `feat/task-history-controls` | review, round 2 | 4 | 0 |
| W5-A first-run | `fix/first-run` | review, round 1 | 5 | 0 |
| W5-B mic-lost | `fix/mic-lost` | fix, round 1 | 6 | 1 |
| W2-D stop-anywhere | none yet | implement | 0 | - |
| W2-B private-fields | `authz/private-fields` | implement | 0 | 7 |

## Known problems

Every open defect, with its state and its fix: [VOICE_OS_KNOWN_LIMITATIONS.md](VOICE_OS_KNOWN_LIMITATIONS.md). What the
product does not try to do: [KNOWN_LIMITS.md](KNOWN_LIMITS.md).

