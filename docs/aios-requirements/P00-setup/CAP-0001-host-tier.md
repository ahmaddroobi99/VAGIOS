---
id: CAP-0001
phase: 0
title: Detect the host and choose a tier
status: draft
owner_plugin: scripts/detect_hardware.py
priority: must
---

## Requirements

REQ-0001.01 (F, must) When the host is inspected, the system shall report the CPU model, the installed RAM, whether a discrete GPU is present, and exactly one tier: A, B, or C.

REQ-0001.02 (F, must) When no discrete GPU with at least 8 GB of VRAM is present, the system shall report Tier C.

REQ-0001.03 (F, must) When a discrete GPU reports at least 16 GB of VRAM, the system shall report Tier A.

REQ-0001.04 (F, must) When a discrete GPU reports at least 8 GB and less than 16 GB of VRAM, the system shall report Tier B.

REQ-0001.05 (F, must) When a discrete GPU is present and its VRAM cannot be read, the system shall report Tier C and shall say that the VRAM was unreadable.

REQ-0001.06 (P, must) The inspection shall print the tier within 30 seconds and shall finish without downloading a model.

REQ-0001.07 (S, must) If the CPU or the memory cannot be read, the system shall report that failure and shall not assign a tier.

## Acceptance tests

AT-0001.01 Run the inspection on this laptop. The report names the CPU, the RAM, no discrete GPU, and Tier C. Compare the CPU and RAM lines with `lscpu` and `free -h`.

AT-0001.02 Feed the inspection a fixture with no discrete GPU, and a fixture for this machine's integrated graphics. Both report Tier C.

AT-0001.03 Feed the inspection a fixture whose discrete GPU reports 16 GB. The tier is A.

AT-0001.04 Feed the inspection a fixture whose discrete GPU reports 8 GB and another that reports 12 GB. Both tiers are B.

AT-0001.05 Feed the inspection a fixture with a discrete GPU and no readable VRAM. The tier is C and the report says the VRAM was unreadable.

AT-0001.06 Time the inspection on this laptop. It prints a tier in under 30 seconds. The network is not required, and no model file appears afterward.

AT-0001.07 Feed the inspection a fixture that cannot provide a CPU or a memory total. The result is a failure, and no tier letter is chosen.

## Innovation cards

INV-0001.02 Tier from discrete VRAM, not from system RAM.

1. **Naive version:** treat 8 GB of system RAM, or shared Intel graphics memory, as a GPU tier and load an 8B planner.
2. **State of the art:** local runners size a model from dedicated VRAM. Shared graphics memory is system RAM, and using it as VRAM swaps the desktop out.
3. **Our twist:** Tier A is at least 16 GB of discrete VRAM, Tier B is at least 8 GB, and everything else is Tier C, including this Acer with integrated graphics. An unreadable VRAM figure stays Tier C and is reported.
4. **Metric:** on this laptop the inspection prints `Tier: C`. A 16 GB fixture prints A. An 8 GB fixture prints B. An unreadable-VRAM fixture prints C.
5. **Kill risk:** a later eGPU or home GPU is missed because the inspection only looks at the laptop. Fallback: the inspection also accepts a configured private-network endpoint, and a better tier is applied only after the owner agrees.

## Open questions

The 30 second bound is a draft target. The spec says the inspection must print the tier. It does not give a time.

## Change log

- 2026-10-29: drafted from Section 5 and the Phase 0 gate. Not reviewed.
