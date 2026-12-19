# Decisions: release-defects (fix/release-defects), 2026-12-19

## D1. N-run-14: a secret's name joined into a longer name withholds its line in the log

- **Decision:** `commands._names_a_secret` (the log's own rule, W5-I E12) counts a `_SECRET_LINE` word when nothing
  but a mark is before it (a stand-alone word, or one joined by `_`, `.` or `-`) or it starts a camel-case word
  (`accessToken`), and after it there is at most a short ending (`_NAME_END`: key, hash, value, b64, base64, id, a
  version) and then nothing that joins it to a longer word. `--db_password X`, `MY_API_KEY X`, `dbPassword=X`,
  `--accessToken X`, `spring.datasource.password X`, `SECRET_KEY X` are withheld in the command and test-run logs,
  as the reply and the model's copy already withheld them.
- **What stays:** a word inside a longer word (`tokenizer`, `max_tokens`, `test_token_refresh`), a file name
  (`secret.txt`, `test_tokens.py`), and a run of characters with `/` or `::` (a path or a test id), so the fix loop
  still reads its files from the log.
- **Alternatives:** (a) the reviewer's one-line hardening (a chunk that starts with `-` counts as stand-alone):
  catches the flag shapes only, not `MY_API_KEY X`, `DB_PASSWORD X` or a sentence; (b) the reply's rule (any match
  anywhere): loses the test ids and paths the fix loop needs (review r1 C1). Chosen: the name's shape, as
  files._LABEL with _LABEL_END already describes a name.
- **Evidence:** the reviewer's probe review-r3-recheck/test_zz_probe_recheck_r3rules.py run against the change: JOINED
  NAMES KEPT IN THE LOG: [] (was 7 of 7); 4 passed. tests/test_scrubbed_logs.py 32 passed, 81 subtests.

## D2. N-run-15: a bracket that never closes is taken as an empty value is

- **Decision:** in `files._value_lines`, a bracket after a secret's name that never closes withholds the lines indented
  deeper than the name (or YAML list items at its indent), as an empty value or a YAML block does, and the scan goes on
  after them; it no longer withholds every later line. This is one rule for the log, the reply and the model's copy
  (all three use `_value_lines`). A bracket that closes still withholds every line to its close, whatever the indent.
- **Trade:** a value cut short before its closing bracket whose lines are not indented (`API_KEY = (` then
  `"hunter2"` flush left, then the output ends) is no longer withheld by this rule; key shapes and named values on
  those lines still are. Formatted code, JSON and YAML indent a bracketed value; the output after an unclosed name
  (the probe's test summary) is what was lost before.
- **Linear time:** as an unclosed bracket no longer ends the scan, the close of every bracket is found in one pass
  (`_bracket_ends`, the next smaller running total of brackets, from the end), not by a walk to the end for each:
  20000 lines of `token = {` take 0.47 s; a walk each would take about 285 s (measured on 300 of them). On 3000
  random bracket texts `_bracket_ends` gives exactly what the old walk gave for every line.
- **Not changed:** a quote that never closes still withholds every later line (a quoted value's lines are not
  indented, so indentation cannot bound it); KNOWN_LIMITS 2.6 says so.

## D3. N-run-15: a FAILED or traceback line keeps the path the fix loop reads

- **Decision:** `commands._log_text` judges a line that starts with what fixes._NODE and fixes._TRACE read (`FAILED
  path.py::test`, `path.py:N:`, `File "path.py", line N,`; `_PATH_HEAD`) by what comes after that start: when a
  secret's name is there, the log keeps the start and writes `[withheld]` for the rest (`app/auth.py:5: [withheld]`).
  A path or a test id is never a secret's name under D1, so nothing a line held as a name is kept.
- **Evidence:** the probe TradeScope: the fix loop finds app/service.py, app/auth.py and app/check.py in the log as in
  the raw output (app/auth.py was lost); a FAILED line with `bad token` in its message keeps its test id.
- **Not changed:** a line that files._withhold withholds (a name with ":" or "=", a key shape) is still withheld whole,
  its path included; the path is usually also on another trace line.
