# Decisions — completion-run-5 — 2026-11-28

Branch `integrate/finish-2026-11-22`, the integrator's last entries of 2026-11-28. It continues
`2026-11-28-completion-run-4.decisions.md`.

## D34. The verified head 0f1412d3 went into `main` by pull request 71

- The whole suite of 0f1412d3 passed (4131 tests), with the commit gate, lint, types and the catalogue check. The
  branch was pushed and merged into `main` by pull request 71 with a merge commit (`main` is eb96b54b, the same
  content as 0f1412d3). No force-push. The owner's word for it: his directives of 2026-11-28 ("push all merge all",
  and the pasted integration directive: merge approved fixes into the integration branch and then into `main`
  according to the repository's policy).
- Voice OS was then stopped with SIGTERM and started again from the main checkout, so that the running build is the
  merged one. The owner's setting for hands-free listening was not touched (it is on, by his own action of the
  morning).

## D35. The README has the section "System design and architecture"

- It is generated (`readme_arch.py` in the evidence folder) from the written results of two read-only readers at
  1f8a62e1, each statement with its file and line there. Because four batches were merged afterwards, two further
  read-only checkers compared the section with what those merges changed; their 47 corrections and 4 additions
  are applied, and one addition of the integrator lists what they did not re-read. Each correction names the code
  that shows it (`architecture/factcheck-A.json`, `-B.json` in the evidence folder).
- The 16 Mermaid blocks are checked for their shape only. No Mermaid engine is installed here, so no diagram was
  rendered: whether GitHub draws each one is not verified.
- The section replaces the three-line paragraph "Architecture"; the older design documents under
  `docs/architecture/` stay and are pointed to from the section's end.
- The README's first screen now leads to the specification, the release report and that section, and its
  paragraph on where the work stands says the present commit, pull request and release status.

## D36. One specification and one release report, written from evidence

- `docs/VOICE_OS_SYSTEM_SPECIFICATION.md` holds the 118 requirement rows of the audit of 2026-11-27 with their
  state at 0f1412d3, the acceptance tests in three classes (automated and simulated; typed on the real desktop;
  the owner's voice at the microphone), the known limits, what is in progress and future, and the owner's open
  decisions. `docs/VOICE_OS_RELEASE_REPORT.md` holds the release status and the six gates.
- Rules of the generator: three independent read-only readers checked every claimed closure at the head, and a
  reader's verdict beats the integrator's claim; a cited test that is not in the head's run as passed makes its
  row unknown; a typed live run is never a microphone result; a microphone item is pending until the owner has
  spoken it.
- One claim of the integrator was wrong and the reader's verdict stands: defect A3 (a key press whose effect cannot
  be seen is recorded as verified and "proved") is open, not partly closed. The effect log says "reported" only
  for self-reported capabilities; a key press is "delivered".
- **The release status is BLOCKED.** 17 of the 118 rows fail, and four release batches are not merged
  (quit-cleanly is built and not reviewed; after-merge-pins is half built; true-words and check-by-area are not
  started). No gate is passed by a claim: GATE-2 and GATE-3 are "not verified" because no guided desktop or
  microphone item was done.

## D37. The older release documents are marked superseded, not deleted

- The owner asked for the unnecessary documents, logs and temporary files to be removed. His pasted directive of
  the same day sets the limits: delete only what is demonstrated to be unnecessary, and nothing during the
  certification.
- Decision: no tracked document is deleted in this run. The eight release documents of 2026-11-27 (six under
  `docs/`, two at the root) get a line at their top that says they describe 4c8b5aa6 and where the current state
  is. A deletion or merge of documents needs its own reviewed batch with the whole suite, because tests and the
  append-only logs refer to several of them; the time left tonight is not enough for that.
- No branch, worktree, stored task, setting or file under the owner's Documents folder was removed or changed.

## D38. Two stale statements corrected

- README: "`what can I say` speaks the list" was wrong since the short help (a reader's finding); it now says what
  the reply is. USER_GUIDE "Status" named 820742e3 as a local branch; it now names 0f1412d3 and pull request 71.
- Left as they are, because the batch true-words owns them and the wording depends on a decision of the owner
  (whether Pause should turn the microphone off in hands-free mode): the sentences in README and USER_GUIDE that
  say Pause turns the microphone off. They are listed as an open defect in the specification.
