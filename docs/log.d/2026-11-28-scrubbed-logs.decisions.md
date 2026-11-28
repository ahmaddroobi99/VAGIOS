# Decisions: scrubbed-logs (W5-I, branch fix/scrubbed-logs, base 5a0bb876)

Source: the security review of W5-S (`state/verification/mission-2026-11-25/untrusted-steps/review-r1-security.json`,
S3 and S5), its last re-check (`review-r3-recheck.json`, R5 and R6), and the security lens of the independent panel
(`panel/B/result.json`, B4, B5, B6). This file builds on W5-S's (`docs/log.d/2026-11-27-untrusted-steps.decisions.md`,
D1 to D10). Each change that adds a question the person will meet is written here before its code (the project's rule
of 2026-11-16) and kept in a commit of its own.

## E1. S5: inside an autopilot plan, a step that reads project files asks before their text goes to a cloud model (written before the code)

**Today (at 5a0bb876).** With `cloud_files yes` (off by default) and a cloud route, "autopilot show my plans" planned
as `{"do": "read the file plans dot txt"}` (the `read_document` capability, tier 0) runs at once, and the plan's check
request to the cloud model carries the file's text, declared `files`; nothing asks. The same holds for every
capability whose reply `consent.REPLY_KINDS` names as project files (`search_docs`, `find_in_files`,
`explain_file`, `project_summary`, ...). `docs/AUTONOMY.md` says of `cloud_files`: "each time after approve". W5-S's
D2 question covers only a command line that prints project content (`stepcheck.prints_files`).

**After.** The D2 destination question (`stepcheck._sends_files`, asked by `ask_first`) covers every step whose reply
may hold project files: a capability whose `consent.reply_kinds` holds `files` (a capability the table does not name
counts as every kind: fail closed), as well as a line that prints project content (D2, D7). It is asked when that
reply would really reach a cloud model: every kind the reply carries is let through by config/agent.txt (for
`read_document`, `cloud_files` alone; for a command line, `cloud_files` and `cloud_command_output`, as in D2), and the
plan's next requests (its check, a decision, a replan) go to a cloud route. The question:

    "Step 1, read the file plans dot txt: it reads project files, and the plan's next requests send that text to
    alpha, then beta models through Alpha Cloud and Beta Cloud, ... Say approve to run it, or reject."

A command line keeps its words ("it prints project files, ..."). "reject" runs nothing; "approve" runs the step and
the plan goes on. With `cloud_files no` nothing is asked, and no request to a cloud model carries a word of the file
(the reply is withheld whole, `consent.compose`, as today). On a local route nothing is asked, as today. A step whose
capability asks its own approve (a tier-2 `explain_file` send) asks this question first, then its own, as D8 does for
a project script.

**Kinds that decide.** The kinds a step's reply carries are its capability's `reply_kinds`, with `files` and
`command_output` for a line that prints project content. A reply that carries a kind whose switch is off is withheld
whole on a cloud route (`compose`), so nothing of it would go and nothing is asked. For `run_command` and `cli_answer`
this is exactly D2's condition (`cloud_files` and `cloud_command_output`), so no question asked today goes away.

**Not changed.** No tier moves. A question asked today is still asked with the same words. The step's own words'
kinds (`PlanStep.kinds`, added to its reply by `consent.widened`) are not used to decide: words a model wrote after
reading project files came from a reply this rule already asked about, or from the observation, whose "last command"
line of a file is left out on a cloud route (D2).

**Alternatives.** (a) Correct the sentence of docs/AUTONOMY.md instead: the text would still go unasked, against the
owner's B2 ("the second half of the release-blocking defect"). (b) Withhold project files from every autopilot request
whatever the switch: `cloud_files yes` would mean nothing inside a plan. (c) Ask in `consent.Gated.ask`, when the
request is sent: a question in the middle of a send has no way to wait for the person.

**Regression tests.** tests/test_untrusted_steps.py FileReplyTests
`test_with_cloud_files_yes_a_read_document_step_asks_before_its_text_goes`,
`test_with_cloud_files_no_no_cloud_request_carries_a_word_of_a_read_document_step`,
`test_a_rejected_read_document_step_sends_nothing`; the D2 tests of ProjectFileOutputTests unchanged.

**Pin moved** (towards asking more): `tests/test_autopilot_private_text.py` `SentWhenAllowedTests.
test_project_files_are_sent_and_declared_when_cloud_files_is_on` pinned the check carrying the file's text with no
question. It now pins the question first ("it reads project files", no check request yet), then, after approve, the
same check carrying the text declared `files`.
