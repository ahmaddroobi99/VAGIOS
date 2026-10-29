---
id: CAP-0005
phase: 0
title: Close the phase only with evidence
status: draft
owner_plugin: docs/PROGRESS.md
priority: must
---

## Requirements

REQ-0005.01 (F, must) The system shall keep spec phase 0 open until the tier has been printed, the planner has answered, and the repository matches Section 13.

REQ-0005.02 (F, must) When that gate passes, the system shall publish version 0.1.0 with a changelog, and shall record what was deployed.

REQ-0005.03 (S, must) The system shall not start spec phase 1 until the owner has reviewed the phase 0 result.

REQ-0005.04 (M, must) The handoff note shall name the current phase, the next step, and every change that still needs the owner.

REQ-0005.05 (P, should) One progress note shall state what passed, what failed, and that phase 0 has no earlier score to compare with.

## Acceptance tests

AT-0005.01 Before the planner has answered, the phase status is not done. After the tier is printed, the planner has answered, and the tree matches Section 13, the status may move on.

AT-0005.02 The published 0.1.0 release contains a changelog. The progress note names the deployed version. A failed health check after deploy rolls back and is recorded.

AT-0005.03 The handoff's next step is the owner's review. No phase 1 branch is opened in the same step as the release.

AT-0005.04 A new session can resume from the handoff alone and can name the blocker without reading the chat.

AT-0005.05 The progress note has three visible parts: passed, failed, and comparison. The comparison says this is the first phase.

## Innovation cards

None.

## Open questions

The release is not cut. The end-to-end workflow has no self-hosted runner, so a tag would queue that job. Whether to register a runner labeled `aios` is a separate owner choice. This draft does not register one.

## Change log

- 2026-10-29: drafted from Section 13a and the Phase 0 gate. Not reviewed.
