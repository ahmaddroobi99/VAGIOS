# Completion audit — 2026-10-29

Scope: reconcile SPEC §§8, 13–15 with source, tests, README and historical
TESTLOG evidence. This is an audit, not approval to start M7. “Built through
M6” describes existing slices, not full acceptance of every requirement.

## Remaining acceptance checklist

| Milestone | Existing evidence | Required closure |
|---|---|---|
| M1 | Hold-to-talk, local recognition, spoken replies; historical latency spikes | Score human speech and confirm microphone/indicator/stop behavior. |
| M2 | Registry, policy, audit, rejection and dry-run tests | Confirm real voice approval/rejection and cancellation; review capability contracts against §6. |
| M3 | Historical native-prompt install in a throwaway profile; exact-match tests | Confirm spoken flow; document daily-profile limitation and obtain approval for any requirement exception. Site-name titles alone do not verify a section or text insertion. |
| M4 | Mousepad insertion/read-back/undo tests | Implement proofreading and rewriting with original/proposal separation and approval; verify revision by voice. Browser insertion remains unverified without read-back. |
| M5 | Local accessible forms, profile facts, preview/approval and JSONL draft metadata | Resume drafting/tailoring is not evidenced. Draft records store field lengths, not recoverable text; version starts at zero per instance. Define and verify durable draft recovery/version behavior without leaking personal data. Firefox forms are unsupported. |
| M6 | Approved-root reads/search/explanation; edit refusal tested | Implement approved edit/test/review path, and verify useful dependency mapping and document summaries against the spec. Confirm project explanation by voice. |
| M7 | Not started | §14 failure matrix, end-to-end tests, recovery, security/privacy review, full resource/latency measurements and documented limits. Vision and extra local inference are optional. |

## Engineering and release checklist

- [ ] Add pinned dependency/project configuration in `pyproject.toml`; current
  `requirements.txt` contains `vosk>=0.3.45`.
- [ ] Run required `ruff`, `mypy --strict src/`, and `pytest`. Their executables
  are absent from `.venv/bin`; installation requires the repository approval gate.
- [ ] Review typing/configs, capability metadata and verification contracts.
- [ ] Document configure, disable, shutdown, update and uninstall procedures.
- [ ] Record full idle/peak RSS, CPU, recognition/TTS latency and cancellation
  latency on the final build. Historical small-model RSS was 166 MB; historical
  read-only M6 process peak was 16928 KB without speech models. Neither is a
  measurement of the current complete application.
- [ ] Confirm all human acceptance steps; automated fakes cannot close them.

## Proposed order at the approval gate

1. Reopen M4 for its missing writing requirements, keeping M7 unstarted.
2. Close M5 and M6 gaps in separate milestone gates.
3. Complete M7 and final manual acceptance.

Before implementing M4, inspect its parser/writer and agree a concrete design
for proofreading/rewrite behavior. No provider, model download or dependency
installation is authorized by this audit.

## Verification in this audit

`PYTHONPATH=src .venv/bin/python -m unittest tests.test_voice_os tests.test_m1 tests.test_m2 tests.test_m3 tests.test_m4 tests.test_m5 tests.test_m6 -q`

Actual result: **145 tests in 2.256s, OK**. No microphone, browser, model download,
package install or desktop setting change was used. See TESTLOG for commands.

## Later readiness implementation — supersedes individual gap details above

User subsequently authorized autonomous cross-phase work. STATUS and TESTLOG
hold the latest checkpoint. Typography cleanup/explicit correction now have an
approved replacement and undo path; editable dictation and factual versioned
resume drafts exist; project config is pinned. Form records remain metadata
rather than recoverable text, and only their version continuity was fixed.
Full grammar/tailoring and project-edit execution are still missing. pytest and
mypy were discovered as importable modules despite absent executable files;
Ruff remains absent. Full strict typing fails and manual acceptance is pending.
This audit's initial test count and “M7 not started” refer to its original review,
not a claim that the later partial hardening constitutes M7 acceptance.
