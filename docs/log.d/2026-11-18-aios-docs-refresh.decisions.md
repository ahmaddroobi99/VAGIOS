# Decisions: the master document refreshed at the integration head (branch aios/docs-refresh)

## 2026-11-18 — AIOS_MASTER.md brought to `feat/aios-general-os` at `0139db7`, without restructuring

Why: the architecture review of `fb898c3` (finding M3) found 1 wrong and 22 stale claims in `docs/AIOS_MASTER.md`,
written at `0733483` before the seven workstreams landed. Each decision below is the refresh agent's, for Ahmad to
confirm.

1. **A status for work on the branch.** A row the integration branch completes reads "Done on
   `feat/aios-general-os` (not in main)", never plain "Done"; §1 defines it. Where the row has a live part, the cell
   adds "live Manual-pending" (nothing was run live). A row the branch only advances keeps its status against `main`
   (Open or Partial) and its evidence cell says what the branch has. Alternative: judge §4 against the branch (would
   call unmerged work Done).
2. **§4.0 keeps its columns.** Rows Done on the branch are shown in the Done column as "+ n on branch" and taken out of
   the column they were in, so every line still sums to its Rows: 670 = 226 + 30 on branch, 165 Partial, 124 Open,
   84 Manual-pending, 27 Deferred, 14 Superseded. Alternative: a new column (changes the table's format, which the
   brief keeps).
3. **Structure kept.** The nine sections, their numbering and every anchor the contents link to are unchanged. §2.1
   "State at the integration head (2026-11-18)" is a boxed paragraph added after §2 and linked from the contents.
   Two headings that nothing links to lost their "tonight" wording, so their anchors change: §8.1 "(in progress
   tonight)" → "(done on the integration branch)", §8.4 "(after tonight)" → "(after the 2026-11-17 program)".
4. **Rows added, none removed:** §3.1 one row (the C1 contract fields); §3.5 three (`state/studio/`,
   `state/theater/`, `state/nav/`); §6.2 #35 (the reviews' open items); §6.3 a group row and #42–#47 (the program's
   live checks, steps in the RC1 checklist); §8.1 a REVIEW group, RV-1..RV-8; §8.2 INT-6 (RC1 papers); §8.3 L-11;
   §9.5 six rows (the I-3, I-4, I-5, I-9 write-ups, the RC1 checklist and rollback); §9.6 eight rows (the program's
   batch records and this one).
5. **Counts from the code at `0139db7`.** Distributions (method, verification, target, flags, C1 fields) are over the
   registry's 159 capabilities, as the first version's were over its 145; tiers over the 160 with
   `install_extension`. Values in `main` are kept beside the new ones ("in main …") wherever they differ.
6. **The integration head is `0139db7`**, this branch's base. The integrator's later commits (`5d8a528` the I-5 and
   I-3 addenda; `544760c`, `8d67845` fixes from a re-check of `0139db7`; `c58b4c8` records) are named in §2.1 but
   not described or merged here; this branch merges nothing (the brief).
7. **Record names.** `aios-docs-refresh`, after the program's `aios-<workstream>` names (integrator decision 8); the
   gate's advice that the branch's last part is `docs-refresh` is accepted.
