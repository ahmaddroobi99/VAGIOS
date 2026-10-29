---
id: CAP-0003
phase: 0
title: Keep a releasable repository
status: draft
owner_plugin: ops/ci
priority: must
---

## Requirements

REQ-0003.01 (F, must) The Phase 0 repository shall contain the Section 13 areas that this phase is responsible for: configuration, the core tree, skills, clients, tests, scripts, docs, and the service unit.

REQ-0003.02 (F, must) The repository shall contain this build specification at `docs/SPEC.md`.

REQ-0003.03 (M, must) After branch protection is on, a direct push to the default branch shall be rejected.

REQ-0003.04 (M, must) Product code shall reach the default branch only through a pull request whose required checks have passed.

REQ-0003.05 (S, must) The repository shall refuse a commit that contains a secret, a model weight, a media file, or a voice recording.

REQ-0003.06 (P, should) The required check on a pull request shall finish in under 10 minutes.

## Acceptance tests

AT-0003.01 List the repository at the Section 13 depth. The Phase 0 areas are present. Empty later-phase behaviour is allowed only as the folders the phase gate already asked for.

AT-0003.02 `docs/SPEC.md` exists and matches the source specification the owner supplied.

AT-0003.03 With protection on, a direct push to the default branch is rejected. The recorded evidence is the rejection from the host.

AT-0003.04 A pull request with a failing required check cannot merge. A pull request with the required checks green can merge.

AT-0003.05 A commit that adds a fake secret is rejected by the hook. A file over 5 MB is rejected. `git ls-files` shows no model weight, no audio recording, and no `.env` payload.

AT-0003.06 The required check's recorded duration on a normal pull request is under 10 minutes.

## Innovation cards

None.

## Open questions

The spec describes two trees. Section L-2 is `kernel/`, `contracts/`, and `plugins/`. Section 13 is `core/`, `skills/`, `scripts/`, and `systemd/`. The Phase 0 gate says the tree matches Section 13, and the product repo was scaffolded that way.

Recommendation: keep Section 13 for Phases 0–8. Treat L-2 as the later plugin split, and do not move the tree until a decision record says so.

## Change log

- 2026-10-29: drafted from Sections 13 and 13a. Not reviewed.
