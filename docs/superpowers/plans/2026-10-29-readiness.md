# Voice OS readiness implementation plan

> **For agentic workers:** Use superpowers:executing-plans inline. User requests autonomous execution across remaining phases.

**Goal:** Improve dictation and interface, close safe local workflow gaps, and report remaining full-spec blockers honestly.
**Architecture:** Keep GTK, the local Vosk recognizer, and the deterministic capability runtime. Add revision previews with expiring approval and verified replacement in Mousepad. Keep broader language rewriting explicitly unavailable until an approved provider exists.
**Tech Stack:** Existing Python 3.14, GTK3, Vosk, unittest; no new runtime service.
**Spec:** docs/SPEC.md; docs/COMPLETION-AUDIT.md.

## Global Constraints
- No package/model download without approval; no new external API.
- No system/browser setting changes; preserve daily browser and existing services.
- Original/proposed text separate until approval; verify insertion and retain recovery.
- No private writing content in audit records.

## Review Focus
- Editor content changes while approval waits: reject replacement.
- Approval expires or is ambiguous: no replacement.
- Stop or focus change during replacement: no subsequent key operation.
- Dictation contains mixed case, literal punctuation and line breaks: preserve them.
- No microphone/model/display: explain failure without automatic downloads.

### Task 1: Revision workflow (M4)
Files: src/voice_os/revision.py, writing.py, ptt.py; tests/test_revision.py.
- [ ] Write failing tests for offline cleanup preserving facts/case, explicit word correction, preview without mutation, approve/reject/expiry, stale content and safe undo.
- [ ] Implement Revision dataclass and pure cleanup; Writer proposal/approval/undo; route reserved commands before dictation. Clearly label bounded cleanup; professional rewrite reports missing provider.
- [ ] Run targeted tests then full unittest discovery.

### Task 2: Dictation and UI
Files: text.py, panel.py, tests/test_voice_os.py, tests/test_panel.py.
- [ ] Test mixed-case typed text preservation, sentence punctuation and paragraph handling; implement without losing Unicode/case.
- [ ] Redesign GTK with clear hierarchy, warm orange accents, transcript cards, collapsed details, recording status and accessible buttons.
- [ ] Add local editable draft mode with explicit insert/clear; command input remains separate. Disable recording while processing and stop recording on focus loss.
- [ ] Compile and construct/destroy GTK offscreen without microphone capture; user confirms visual/live audio.

### Task 3: Recovery, privacy and release evidence
Files: stt.py, desktop.py, forms.py, pyproject.toml, README.md and tests.
- [ ] Test missing-model refusal without download; fix automatic fetch.
- [ ] Test clipboard/PRIMARY restoration and failure behavior; repair clipboard handling.
- [ ] Test form draft version continuity across session restart; retain metadata-only storage.
- [ ] Add pinned project configuration from installed metadata; run available checks. Install check tools only after approval.
- [ ] Run full regressions, local health check, startup smoke, resource samples; document actual results and manual acceptance steps.

### Task 4: Full-spec completion gate
- [ ] Reconcile audit checklist with delivered features and evidence.
- [ ] Name remaining resume generation, project write runtime, provider, browser verification and human acceptance blockers precisely. Do not invent completion.
- [ ] Update STATUS/DECISIONS/TESTLOG and README with run/configure/disable/update/uninstall; review diff.

## Progress
- Plan written; branch feat/end-to-end-readiness created. Existing documentation changes preserved.
- Ruling: use existing checkout on feature branch to retain shared venv/models and uncommitted audit; no worktree copy.
- Ruling: user requested autonomous work, so skip intermediate design/plan approvals. Restricted installations and manual acceptance still gate dependent operations.

## Execution checkpoint

- Task 1: local typography/correction previews, expiring approval, exact target
  clipboard reads, verified restoration and rejection/stale/focus tests implemented.
  Professional rewriting remains gated on provider selection.
- Task 2: draft mode, exact reviewed insertion, case/newline preservation and GTK
  styling implemented; layouts rendered/inspected; live microphone acceptance pending.
- Task 3: no auto-download, low-memory refusal, clipboard guard/restoration, form
  version recovery, pinned configuration and release documentation implemented.
  Whole-source mypy fails; Ruff approval pending. Synthetic resource/cancel probe
  recorded. Full failure matrix and real desktop measurement remain incomplete.
- Task 4: STATUS, TESTLOG, ENV, DECISIONS and manual checklist updated. Full-spec
  acceptance not achieved. No merge/push or background job.
- Independent review identified five Important issues; all reproduced RED and
  fixed GREEN. Final full suite: 168 passed in 2.57s at this checkpoint.
- Ruling: revision source/proposal limited to 600 characters so the entire change
  can be reviewed; larger-document revision requires a later full preview surface.
- Ruling: factual resume templates do not substitute for job tailoring; the
  latter remains explicitly missing until an approved language path is available.
