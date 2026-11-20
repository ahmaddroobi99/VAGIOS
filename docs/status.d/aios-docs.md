# Batch aios-docs (aios/docs)

- Milestone: the 2026-11-17 program (Ahmad's brief, [aios/GENERAL_OS_DESIGN.md](../aios/GENERAL_OS_DESIGN.md) §0
  point 1), workstream DOCS: every document summarised into one, requirement status, work breakdown.
- Scope: documentation only: `docs/AIOS_MASTER.md` (new, 9 sections, about 2,000 lines), one "Start here" line near
  the top of `README.md`, this batch's entry files. No code or test change; no existing document moved, renamed or
  deleted; STATUS, DECISIONS and TESTLOG untouched.
- Checklist: §1–§3 [x]; §4 requirements catalogue [x] (670 rows: Done 226, Partial 168, Open 151, Manual-pending 84,
  Deferred 27, Superseded 14); §5–§7 [x]; §8 work breakdown [x]; §9 document map [x]; README pointer [x]; links
  resolve [x]; gate [x]; independent review [ ]; merge into `feat/aios-general-os` (integrator) [ ]; merge into
  `main` (needs Ahmad) [ ].
- Blockers: none.
- Next: the integrator merges it first (design §1) and updates §3, §4.8, §4.10 and §7 when the other workstreams
  land (§8.1 DOCS-4).
- Resources: no process started; read-only registry introspection only.
