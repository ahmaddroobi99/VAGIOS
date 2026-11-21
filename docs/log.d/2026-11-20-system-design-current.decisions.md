# Decisions — system-design-current — 2026-11-20

## Document the inspected implementation

- Decision: create `docs/SYSTEM_DESIGN_CURRENT.md` as a complete system-design snapshot at `9096ede6bbc378d8839d71474e7a21f09f1e8579`, with source links, diagrams, data contracts, operations, verification and limitations.
- Alternatives: copy the older ARCHITECTURE/SYSTEM_DESIGN_HANDOFF pages; fetch/pull remote work; change the central milestone status.
- Reason: the user requested the project in its current state. Current source includes Console/Studio/Theater and gateway changes beyond the older central status, while several branch records still say unmerged. Repository state was clean before creating the documentation branch. No remote update was requested.
- Evidence: `git rev-parse HEAD`; direct source introspection; independent runtime and apps/storage reviews. Counts: 185 source Python files, 174 test files, 159 registry capabilities plus installer, 23 packs, task schema 4, context schema 2, effect guard off.

## Reinvoke the existing application without restarting a live process

- Decision: run the existing launcher and read-only startup check on the host after checking running processes and ports.
- Alternatives: terminate/restart the running process; treat the sandbox's unavailable audio devices as a host fault; launch a second runtime.
- Reason: `AGENTS.md` prohibits stopping/restarting existing services. The user authorized rerunning the project; its supported single-instance launcher acknowledges the current process and raises its window.
- Evidence: `./voice-os` exited 0 with `Voice OS is already running. Its window is in front.` Host `./voice-os check` exited 0 and listed three capture devices. The earlier sandbox check exited 1 with no microphone listed. No claim is made that the existing process reloaded this source revision or that a human verified its window.

## Keep verification bounded and serialized

- Decision: queue a focused set of current runtime/contract/apps tests behind the shared pytest lock; do not force-release it or run the whole suite concurrently.
- Alternatives: bypass the lock or start the full historical acceptance suite despite memory pressure.
- Reason: initial available memory was about 0.6–0.8 GiB, and another verification run owned the shared lock. Historical full runs exceeded 1 GiB runner RSS. No production behavior is being changed.
- Evidence: `free -m`, `lslocks`, the dated gateway test log and the fresh session test log. Memory later recovered to 2,632 MiB available; the separate shared lock remained occupied at that observation.

## Preserve meaningful limits in the design

- Decision: distinguish gateway-mediated callers from the still-off primitive guard; configured consent from per-action confirmation; static Studio analysis from observed traces; Theater fiction from executed work; core Console read-only telemetry from app-derived writes.
- Reason: these distinctions materially affect what the current implementation promises.
- Evidence: `authgate.MODE`, `Gateway._consented`, `report.AgentSettings/_read`, `panel._hands_free_ready`, `console/apps.py`, Studio/Theater route handlers. Two independent document reviews also corrected hands-free default-on behavior and recovery of dead writers' unfinished attempts.

No new capability, dependency, permission, setting, external integration or milestone transition was introduced.
