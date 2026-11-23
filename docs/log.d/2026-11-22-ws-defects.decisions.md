# Decisions — ws-defects — 2026-11-22

Branch `fix/ws-defects` from `test/ws-gap-coverage` 31dceef0 (which is `main` 19b68814 plus the WS gap tests), worktree
`.claude/worktrees/ws-fix`. Brief: fix the product defects the WS gap tests found (docs/verification/2026-11-21/
WS_GAP_MAP.md, Defects D1-D3, and observations O-7 and O-4), test first, one commit per defect (D1 with O-7).

## D1. A reply that is not a chat-completion object is an answer that could not be read (WS07-D1, O-7)

- **Decision:** `llm.CloudModel._ask_model` reads the body inside the request's `try` and parses it after it
  (`_json_object`): a body that is not UTF-8 JSON, or JSON that is not an object (a list, null, a number), is
  `Answer(problem="<provider> sent an answer I could not read.")` with `sent` True, HTTP code 0, and "unreadable" in
  the usage log. Inside an object, `choices` that are not a list, a first choice or `message` that is not an object,
  and `usage` that is not an object are taken as absent, so such a body is "<provider> returned no answer." as `{}`
  and `{"choices": "none"}` already were; a token count that is not a whole number counts 0 (`_count`). The
  prompt-only path (`_ask_prompt`, Developers Digest), which `_ask_model` hands the request to, had the same two
  faults and is read the same way.
- **Fall through and consent:** code 0 is what a timeout returns, so `CloudModel.ask` asks none of the provider's own
  fallback models and `ModelChain.ask` moves to its next member, once: no new path. `ModelChain`, `consent.Gated`
  and `bound_model` are unchanged, so the providers asked are the ones the person's consent already covered, and
  Stop is checked before each as before (`budget.check()` is untouched).
- **`sent`:** True for an unreadable body (the request left and the provider answered). Before, a body that was not
  JSON reached the network branch and `may_have_left(JSONDecodeError)`, which is True too: the consent record does
  not change; only the words do (O-7).
- **Words (O-7):** "<provider> sent an answer I could not read." beside the existing "<provider> returned no
  answer." and "<provider> did not answer in time.". No test pinned the old words for this case (`grep -rn "could
  not reach" tests/`: none), so no test was changed for them. The usage log's problem word for it is "unreadable"
  (only `llm.py` usage lines show it, as "failed (unreadable)"; no test pins "unreachable").
- **Local model:** `assistant.LocalModel.ask` read `reply.get("message")` the same way; it is reachable, because
  `models.http_fetch` returns whatever JSON the server on this computer answers. A reply that is not an object is
  "The local model sent an answer I could not read." (sent True, no metrics of the reply); a `message` that is not
  an object is "The local model returned no answer.". The test found one more fault there: a `null` reply was taken
  for "no exception" (`reply is None`) and came back as an empty answer with no problem, which `ModelChain.ask`
  takes as answered; the branch now tests the problem, not the reply. A local reply's token counts that are not
  numbers (`int(...)` in `LocalModel.ask` and `models.ModelManager.record`) and `/api/tags` answered with something
  that is not an object (`models.ModelManager.installed`) still raise: left as they are (the server is on this
  computer only; a change to voice_os.models is outside this fix), listed in the status file's findings.
- **Alternatives:** catch AttributeError around the parse (would hide other faults and still say nothing true);
  treat a malformed body like 503 so the provider's own fallback models are asked (more requests than a timeout
  makes, and a change to which models are asked).

## D2. The time-limit reply says the steps done and every step not run (WS05-D2)

- **Decision:** the `MAX_SECONDS` branch of `Orchestrator._run` returns, as the long-task budget branch just above it
  does, the steps done first and then every step from the one it stopped before: `" ".join([*done, "I stopped before
  step N: the task ran longer than 5 minutes. I did not run: <steps[N-1:]>."])`. The branch's own sentence is kept
  word for word (the budget path's "of <total>" and "because" are not taken over: no change beyond the fix).
- **A test changed:** `TaskTimeLimitTests.test_a_task_past_its_time_limit_runs_no_further_step_by_itself` pinned the
  reply's start (`startswith("I stopped before step 2: ...")`); the step done is now said before that sentence, so the
  line asserts the sentence with `assertIn`, and the new test
  (`test_the_time_limit_reply_names_every_step_it_did_not_run_and_the_steps_done`) pins the whole reply exactly:
  step 1's own reply, the sentence, and both steps not run. Nothing else in the old test changed.
- **Alternatives:** say the step done after the stop sentence (keeps the old start, but in the other order from the
  budget path, which the brief asked to be consistent with).

## D3. A Theater episode and its player say they are simulated (WS09-D3)

- **Decision:** `theater.episode.generate` puts `"simulated": true` in the episode, after `id`; the memories store
  (`theater.store.Memories._load_path`, used by `load` and the index rebuild) sets it true on every load, so an
  episode kept before the field existed, and a file that says false, read as simulated: the Theater only ever
  generates episodes. The player page (`theater/static/index.html`, which the console serves at `/apps/theater/` and
  `theater.export.render` inlines into every exported file) shows a "Simulated" badge beside "Theater" in its header,
  with a title saying that every person, company, chat and run in the episode is invented; its look is one rule in
  `theater.css` (`.th-simulated`), no inline style (the console's CSP: `test_the_console_app_interface`).
- **Not changed:** the memory index's entries (`entry_of`): every entry is a Theater memory; the player's script.
- **Tests that pin the episode or the page, checked:** `test_theater_episode.py` (no test pins the key set; the
  brand check reads strings only), `test_theater_store.py` (a loaded memory equals the kept episode: a generated
  episode carries the field, so it still does; the page has no inline script or style), `test_theater_cli.py` (the
  escaped title; the exported page still has two `</script>`), `test_studio_theater.py`, `test_console_apps.py`:
  run in the focused set, unchanged.
- **Alternatives:** `setdefault` on load (a file that says false would read as real); a label drawn by `player.js`
  from the field (no label when the script does not run; the static text shows without it).

## D4. The task store scrubs deleted rows itself (WS06 O-4)

- **Decision:** `TaskStore._connect` runs `PRAGMA secure_delete=ON` on every file connection and on its in-memory
  one, as `contextstore.ContextStore._connect` does, so a forgotten or trimmed task's goal and steps are overwritten
  with zeros in `tasks.sqlite3` whatever SQLite build Voice OS runs on. The read-only session copy
  (`sessiononly.session_copy`) is in memory only and is not changed.
- **Test:** `SecureDeleteTests` makes every `sqlite3.connect` start with the pragma off, as a build compiled without
  `SQLITE_SECURE_DELETE` starts (this machine's 3.46.1 is compiled with it, so the default would not show the fault):
  the pragma read on the store's own connection is 1, and a forgotten goal's bytes are gone from the file and its
  journal. Both failed on the unfixed tree (0; "kalman" still in the file).
- **Spike:** the pragma reads nothing from the file (`PRAGMA secure_delete=ON` on a file of garbage succeeds; the
  store's `PRAGMA quick_check` then fails as before), so a damaged file is set aside exactly as before.
- **Cost:** freed content is written over on delete only (forget, and the trim to `KEEP_TASKS`).
