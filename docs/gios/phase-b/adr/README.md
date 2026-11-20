# Architecture decision records (GIOS Phase B)

One decision per record. Status is one of **Accepted (Ahmad, date)**, **Accepted for Phase C unit N** (this
specification adopts it for that unit; Ahmad reviews it with the PR), or **Proposed** (no code follows until Ahmad
accepts it). Line numbers are at `5f3afbf`.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-types-land-with-real-callers.md) | A new type lands only with real code that uses it | Accepted (Ahmad, 2026-11-11) |
| [0002](0002-tighter-line-budgets.md) | `ptt.py` ≤ 1,945 and `autopilot.py` ≤ 1,092 lines, never raised | Accepted (Ahmad, 2026-11-11) |
| [0003](0003-modular-monolith-no-folder-moves.md) | Everything stays in `src/voice_os/`; incremental extraction, no §8 folder moves | Accepted (Ahmad, 2026-11-11) |
| [0004](0004-one-lifecycle-vocabulary.md) | One lifecycle vocabulary that maps the five existing ones; stored strings unchanged | Accepted for Phase C unit 1 |
| [0005](0005-new-contracts-are-leaf-modules.md) | New contracts live in leaf modules that import nothing from `voice_os` | Accepted for Phase C unit 1 |
| [0006](0006-one-authorisation-decision.md) | One authorisation decision that every acting path calls | Proposed |
| [0007](0007-quoted-data-type.md) | One `QuotedData` type is the only way untrusted text reaches a model | Proposed |
| [0008](0008-parameter-schema-reads-existing-files.md) | A typed, versioned parameter schema that reads today's `config/` files unchanged | Proposed |
| [0009](0009-persisted-formats-change-only-by-migration.md) | Persisted formats change only by an explicit, one-way, backed-up migration | Accepted for Phase C unit 1 |
