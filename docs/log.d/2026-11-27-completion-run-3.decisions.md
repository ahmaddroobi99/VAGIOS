# Decisions — completion-run-3 — 2026-11-27

Branch `integrate/finish-2026-11-22`, the integrator's entries for the merge of budget-and-guards.

## D5. budget-and-guards is merged as reviewed; what stays open from its review

- Decision: merged at 88107254. The reviewer approved (13 mutations, each caught by the change's tests; a cap
  reached between the question and the send gives "The cloud models changed since I asked, so I sent nothing.").
- Open, recorded for a later batch, none blocking:
  - F1 (low): the day's spend-cap mark is written from read paths (`status()` and `ready()`), so `./voice-os check`
    run beside a running Voice OS writes the usage log and can take the one spoken notice of the day.
  - F2 (low): the test suite's network guard does not judge reverse DNS, and a name given straight to `connect` is
    looked up before the refusal.
  - F3 (low): nothing enforces that the list of capabilities never run on a fake only shrinks.
  - A read-only or dry-run run has no spend cap. The coordinator's answer to the batch said such a run "has no log
    to read"; that was wrong (it only does not write the log), and a cloud request made in such a run still costs
    money. `docs/AUTONOMY.md` says so until a batch makes the cap hold in every mode.
  - After review-fixes-security is merged (it rewrites `report.read_guard`): check that a `spend_cap` line that
    cannot be read does not lower a valid `effect_guard` line. At budget-and-guards' base it did, as any
    unreadable line did.
- The batch's two suite guards (no test reaches the network; no test module changes `state/`) and its ratchet ran on
  41 test files on its branch. The whole-suite run of this merge is their first full run: a failure there that
  names "next-steps C-6" or "p7-p8 NFR-006.2" is a defect of the failing test, to be fixed in that test.
- Evidence: `state/verification/mission-2026-11-25/budget-and-guards/review-r1-full.json`, `result.json`.

## D6. The settings document describes the spend cap

- Decision: `docs/AUTONOMY.md` gains a paragraph on `spend_cap` after the table of switches: what is counted, the
  sentence the person hears once a day, that one request can go past the cap, that caps are per provider name, what
  an unreadable line does, and that read-only and dry-run runs are not capped.
- Reason: handed over by the batch (the file was outside its list). Each sentence was checked against
  `src/voice_os/llm.py` (`CloudModel.ready`, `DaySpend`) and `config/agent.txt` at 080bf045.
