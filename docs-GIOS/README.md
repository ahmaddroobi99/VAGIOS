# GIOS / AIOS-X 2031: the long-range direction

Added by Ahmad on 2026-11-11. These three documents are the target direction for Layla (AIOS) from now on. They
describe a proposed architecture; nothing in them is implemented by being written here.

| File | What it is |
|---|---|
| `1.md` | Master engineering directive: non-negotiable rules, the 12 architectural planes, parameterization, autonomy control, data contracts, execution model, the five-generation roadmap (2026–2031), repository boundaries, benchmarks, and the phased process (A reconnaissance, B specification, C foundation, D validation). |
| `2_adv.md` | The architecture argument: why a planes-based, parameterized design, cognitive routing beyond one model, goals instead of commands, the autonomous runtime, multi-agent design, memory as a world model, feedback loops, technology choices, the evolution plan and engineering metrics. |
| `AIOS-X_2031_50_Architecture_Diagrams.md` | 50 Mermaid diagrams of the same design, with an index, ownership and development sequence. |

## How it is applied

The directive's own process is followed, one gated phase at a time:

1. **Phase A, reconnaissance** (no behaviour change): an inventory of the real repository mapped onto the 12 planes,
   what is implemented, partial, experimental or only proposed, with evidence.
2. **Phase B, specification**: target architecture, decision records, parameter schema, contracts, execution state
   machine, security and recovery models, migration strategy and roadmap, each compared with what exists.
3. **Phase C, foundation**: the smallest independently testable improvements, in the directive's order unless the
   repository shows a better one; each with tests, review and a PR.
4. **Phase D, validation**: real measurements only.

The rules in AGENTS.md still apply and win on any conflict: risk tiers from code, approvals bound to exact actions,
untrusted input as data, no secrets in prompts or logs, no covert recording, Ahmad merges.
