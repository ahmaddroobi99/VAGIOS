---
id: CAP-0004
phase: 0
title: Run the local planner after approval
status: draft
owner_plugin: models/manifest.yaml
priority: must
---

## Requirements

REQ-0004.01 (F, must) When the owner approves the local model server, the system shall be able to run the Tier C planner named in Section 5.

REQ-0004.02 (F, must) When the owner approves the download, the system shall store the Tier C planner and the Tier C coder, and shall check each file against the published digest.

REQ-0004.03 (F, must) When the planner receives one short prompt, the system shall return a text answer produced by that model.

REQ-0004.04 (P, must) While one language model is loaded, the system shall not load a second language model.

REQ-0004.05 (S, must) The system shall not install the model server, shall not add swap, and shall not download weights until the owner approves that specific change.

REQ-0004.06 (R, must) If the planner cannot load because memory is insufficient, the system shall say so and shall leave the phase gate unpassed.

REQ-0004.07 (S, should) When the owner approves the memory change, the system shall add at least 8 GB of swap and shall leave the existing compressed swap in place.

## Acceptance tests

AT-0004.01 After approval, a one-line prompt to the Tier C planner returns text. The model name in the request is the Section 5 Tier C planner.

AT-0004.02 After approval, both the planner and the coder are present locally. Each digest matches the manifest. A mismatched digest is refused.

AT-0004.03 The same prompt run used for AT-0004.01 is stored with the answer and the model name. The answer is non-empty text.

AT-0004.04 Start a load of the planner. A request to load the coder at the same time is refused, and only one model process holds the weights.

AT-0004.05 With no approval variable set, the install script, the swap script, and the download script exit without changing the system. Confirm with the package list, `swapon --show`, and the model directory's file list before and after.

AT-0004.06 Simulate or hit a load failure from low memory. The report names the failure. The phase gate stays open.

AT-0004.07 After the swap approval, `swapon --show` lists at least 8 GB of file swap and still lists the compressed swap that was already on.

## Innovation cards

None. The one-model rule is a host constraint from Section 5, not a new method.

## Open questions

This gate is already waiting on three approvals. Nothing in this draft grants them.

1. Install the local model server. The installer asks for privileges.
2. Add an 8 GB swap file. Current swap is about 3.7 GiB of zram.
3. Download the Tier C planner `qwen3:4b` and the coder `qwen2.5-coder:3b`. Free RAM was about 2.5 GiB when this was last measured, so the first load can spill into swap.

Digests in the manifest are still empty. AT-0004.02 cannot pass until a download prints a digest and that digest is written down.

## Change log

- 2026-10-29: drafted from Section 5 and the Phase 0 gate. Not reviewed.
