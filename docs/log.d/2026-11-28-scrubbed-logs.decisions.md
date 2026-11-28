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

## E2. R5 and R6: the destination question's approve binds the cloud models it named (written before the code)

**Today (at 5a0bb876).** With `cloud_files yes` and `cloud_command_output yes`, no route lines, and Alpha Cloud in its
no-credit pause (`CloudModel.ready`, `NO_CREDIT_SECONDS` 600) when the plan reaches `cat plans.txt`, the question names
Beta Cloud alone ("... send that text to beta models through Beta Cloud, ..."). The pause ends while the question
waits; after "approve" the file's text goes to Alpha Cloud too, in the check and in the decide request (the
re-checker's probe `TransientRouteChange`). The question names the routes ready when it asks; each later request goes
to the route ready when it is sent (`consent.Gated.ask` computes it then), and nothing binds one to the other. A file
explanation's approve fails closed in the same case (`llm.routed`, `ROUTE_CHANGED`).

**After.** Two parts, both towards asking more or sending less:

1. *At the approve.* Before the step runs, the reason is computed again. When it is not the one asked (the cloud
   models changed while the question waited), nothing runs and the person is asked again, with the models of now:
   "The cloud models changed since I asked, so I ran nothing. Step 1, run command cat plans.txt: it prints project
   files, and the plan's next requests send that text to alpha, then beta models through Alpha Cloud and Beta Cloud,
   cloud models each named in the plan. Say approve to run it, or reject." (when in doubt, ask again, as the
   section says). When the reason is now empty (nothing of it would reach a cloud model any more), the step runs
   at once, since the approve covered more than now happens.
2. *For the plan's later requests.* The approve binds the cloud models its question named to that plan (the
   autopilot's session, in memory only): a later request of the plan on a cloud route carries project-file text only
   when every model of its route is one an approve of this plan named (each approve's models; two approves of one
   plan: the models both named). Any other cloud request of the plan carries none of it: the part is left out whole
   and the request says "[checked on this computer; the details stay private]" in its place, as for a switch that is
   off. A question cannot be asked in the middle of a request, so the text is withheld rather than asked again. A
   plan with no such approve sends no project-file text to a cloud model (fail closed; under E1 every step whose
   reply holds project files asks first when its text would go, so this only removes text nobody approved for that
   model). On a local route nothing changes.

**R6.** The two route-line tests of W5-S used one route line (`route check beta`) whose plan route (the default
chain) already named both clouds, so naming only the last route passed. A test with `route check beta` and
`route plan alpha` (neither route covers the other) asserts that the question names both and that the file text
reaches exactly Alpha and Beta.

**Corrected premise.** D10's alternative (b) was set aside because "a route line changes only when config/agent.txt
is edited during the question". That is not so: `route_label` leaves out a member whose `ready()` fails (a no-credit
pause, a spend cap reached), and `models_now` leaves out models with no credit.

**Not changed.** No tier moves; no question asked today goes away or loses a word. The file explanation's own
binding (`llm.routed`) is untouched.

**Alternatives.** (a) Only part 1: the window between the approve and a later decide request stays open (a plan's
later requests can come minutes after). (b) Only part 2: the approve would still let the plan's text reach fewer
models than named without the person knowing; harmless, but part 1 costs one comparison. (c) Ask again in the
middle of a later request: a send cannot wait for the person.

**Regression tests.** tests/test_untrusted_steps.py RouteBindingTests
`test_a_cloud_that_comes_back_while_the_question_waits_is_asked_about_again`,
`test_a_cloud_that_comes_back_after_the_approve_gets_none_of_the_file_text`, ProjectFileOutputTests
`test_with_route_lines_for_check_and_plan_the_question_names_both_and_only_they_get_the_text` (R6).
