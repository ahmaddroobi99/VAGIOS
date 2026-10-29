# PROMPTS.md — What to type into Grok

One command per session. Every command ends at a **gate**: Grok stops, shows evidence, and waits. You read, then reply `approved` (plus any decisions) to move on.

```text
            you paste a command
                    │
                    ▼
   ┌──────────────────────────────────┐
   │ Grok reads AGENTS.md (rules)      │
   │ + docs/SPEC.md (what)             │
   │ + docs/STATUS.md (where we are)   │
   └────────────────┬─────────────────┘
                    ▼
        works ONE stage, logs evidence
                    │
                    ▼
     ┌──────── GATE: stop + report ────────┐
     │ evidence · next plan · questions     │
     └────────────────┬─────────────────────┘
                      ▼
      you: "approved" + decisions ──► next command
```

```text
M0 discover ─► M0.5 spikes ─► M1 voice ─► M2 runtime ─► M3 browser
   (read-only)   (approved       slice        gate+log      extension
                  installs)                                  install
                                     ─► M4 dictation ─► M5 forms/resume ─► M6 files ─► M7 harden
```

---

## 0. One-time setup (terminal)

```bash
mkdir -p ~/projects/voice-os && cd ~/projects/voice-os
unzip ~/Downloads/voice-os-kit.zip -d .     # AGENTS.md, PROMPTS.md, docs/, .grok/
git init && git add -A && git commit -m "docs: spec and agent rules"
grok
```

`AGENTS.md` is read by xAI's Grok Build CLI; `.grok/GROK.md` is the same file for the community `grok-cli`. Keep both identical if you edit the rules. Git lets you review and revert every change Grok makes.

If your Grok has a plan mode, use it for M0.

---

## 1. Kickoff — M0 discovery (read-only)

```text
Read AGENTS.md and all of docs/SPEC.md before doing anything.

Run milestone M0 — read-only discovery — as defined in SPEC §13 (M0), using the probes in SPEC Appendix D, and check every risk R1–R13 in Appendix A against this machine.

Allowed: read-only commands; creating docs/ENV.md, docs/STATUS.md and docs/DECISIONS.md in this repo.
Not allowed: installing anything, editing files outside this repo, sudo, changing browser/desktop/system settings, starting or stopping services, downloading models.

Then stop at the M0 gate and give me, in this order:
1. Environment summary — each fact with the command that produced it — and anything that contradicts the spec.
2. Services already running on this machine and the CPU/RAM headroom they leave.
3. Architecture diagram (ASCII) and component table mapped to the src/ layout you propose.
4. Threat model and risk-tier table (SPEC §9), with R1–R13 each marked confirmed / not an issue / unknown.
5. Dependency comparison per concern (Appendix C) with RAM/CPU estimates and install/uninstall method.
6. File tree for M0.5 and M1 only — no empty modules for later milestones.
7. The M0.5 spike plan and the M1 plan, with acceptance tests.
8. Test, rollback and uninstall plan.
9. The decisions I must make, each as a short multiple choice with your recommendation first.
```

---

## 2. M0.5 — Feasibility spikes

```text
Approved decisions: <paste your answers, or "your recommendations">.
Approved packages: <list them, or "exactly the ones in your M0.5 plan">.

Run M0.5 spikes S1–S7 from SPEC Appendix B in spikes/, using only the approved packages inside .venv (nothing system-wide unless listed above). For steps that need me — speaking, listening, clicking Cancel on a browser dialog — give me numbered MANUAL steps and wait for my results. Log every run in docs/TESTLOG.md with the real numbers.

Stop at the gate with: go/no-go per spike, the stack you propose to lock into docs/DECISIONS.md, and any spec changes you recommend (proposed, not applied).
```

---

## 3. Each milestone M1 … M7

Paste the template, replacing `<n>` and adding that milestone's focus line from the table below.

```text
Approved. Start M<n> (SPEC §13 M<n>; acceptance scenarios in SPEC §17 where they apply).
Focus: <focus line>

First, in under 15 lines: scope, files you will create or change, any new dependency (if any, stop for approval), and the acceptance tests.
Then build it as one vertical slice, run the tests, measure resource use, update STATUS/DECISIONS/TESTLOG, and give me MANUAL steps for anything that needs the mic, speakers or my real browser.
Stop at the M<n> gate.
```

| M | Focus line |
|---|---|
| M1 | Push-to-talk → command STT → open/focus an allowlisted app → verify the window → speak the result. "Stop" works with the network off. |
| M2 | Every M1 action now runs through registry → policy gate → executor → verifier → audit log, with dry-run preview and the status panel. |
| M3 | Acceptance = SPEC §17 scenario 1 on a well-known extension I name at test time. Handle R1–R3 exactly as decided in M0.5. |
| M4 | Dictation into Mousepad and a Firefox textarea; proofread and rewrite keep the original until I approve the replacement. |
| M5 | Use a local test form served from tests/fixtures on localhost — never a real job site in automated tests. Resume facts only from the approved file. |
| M6 | Search and read only the approved roots listed in config; read-only code understanding of one repo I name. |
| M7 | Run the full SPEC §14 matrix, measure footprint, and write the known-limitations section. |

---

## Utility commands

**Resume a new session**
```text
Resume. Read AGENTS.md, docs/STATUS.md and docs/DECISIONS.md, tell me in 5 lines where we are and what's next, then continue the current milestone up to its gate.
```

**Something broke**
```text
This failed: <paste error or what happened>. Reproduce it first, state the root cause with evidence, then fix the smallest thing and re-run the failing test plus the milestone suite.
```

**Before you approve a gate**
```text
Before I approve: audit this milestone against AGENTS.md §4–§6 and SPEC §9. List each possible violation with file:line, fix the real ones, and show the test run.
```

**Too big**
```text
This is too big. Cut M<n> to the smallest slice that proves <outcome>; move the rest to a "Later" list in docs/STATUS.md.
```

**Undo**
```text
List every file, package and config change since commit <hash>, and give me the exact commands to revert them. Don't run them.
```
