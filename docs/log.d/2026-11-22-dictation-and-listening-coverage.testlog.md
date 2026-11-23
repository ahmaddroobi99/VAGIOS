# Test log — dictation-and-listening-coverage — 2026-11-22

Branch `feat/dictation-and-listening-coverage` from `integrate/finish-2026-11-22` = 250b2449, worktree
`.claude/worktrees/req-dictation-and-listening-coverage`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the
worktree root (pyproject's `pythonpath = src`). Every pytest ran under `flock -w 3600
/home/ahmad/Desktop/OS/state/pytest.lock` (the gate takes the lock itself). Times are MST. Raw outputs:
`state/verification/finish-2026-11-21/req-dictation-and-listening-coverage/` (local, ignored state). Every test runs on
fakes, generated audio and temporary folders: nothing here is a live microphone, speaker, browser or desktop result.

## Test first

| When | Command | Result |
|---|---|---|
| 10:31 | `pytest tests/test_listen_dictation_controls.py -q -p no:cacheprovider` (before any product change) | FAIL as intended: 1 failed, 10 passed, 2 subtests passed in 2.76 s. The failure: `PunctuationTests::test_comma_and_bullet_point`, `'Shopping list: bullet point milk bullet point eggs' != 'Shopping list:\n- milk\n- eggs'` (no "bullet point" yet). The 10 others pin behaviour that exists (decisions D3) |
| about 10:33 | `pytest tests/test_listen_dictation_controls.py tests/test_voice_os.py tests/test_dictation.py tests/test_dictation_commands.py -q -p no:cacheprovider` (after the `text.py` change) | 1 failed, 95 passed, 2 subtests: the new test's own listen-mode expectation was wrong (listen mode's write activates the target window first, so `keys` held `activate:7`); the expectation was corrected to "no new key, no Return", no product change |
| 10:42 | `pytest tests/test_listen_dictation_controls.py -q -p no:cacheprovider` | PASS: 11 passed, 2 subtests passed in 2.48 s (`run2-controls-after-text.txt`) |
| 10:54 | `pytest tests/test_listening_pins.py -q -p no:cacheprovider` (no product change for these) | PASS on the first run: 7 passed, 8 subtests passed in 0.40 s (`run3-pins-first.txt`): pins of behaviour that exists (decisions D3). The isolation test then got a self-check that its watch does see a written file and a socket |

The exploration runs before the tests (`scratchpad/explore1.py`–`explore3.py`, with `PYTHONPATH=src:.`): a single
command's audit record and snapshot carry a task id, its one-step task stores a checkpoint; a Bridge stand-in that goes
quiet mid dictation makes "send it" wait 2.0 s and refuse with no key, paste or approval, while dictation stays on.

## Continuation, 2026-11-23 (after a usage-limit stop at about 10:50 on 2026-11-22, before any commit)

The stopped session left `text.py` changed, both test files written (`test_listening_pins.py` parked in the notes
folder) and nothing committed. This session: the `text.py` change was set aside (`git checkout`), the punctuation test
split into `PunctuationTests::test_comma` (a pin) and `::test_bullet_point` (the test of the fix), the pins file's
three `tempfile.mkdtemp()` folders replaced by folders removed at test end, and both files run on the unchanged code.

| When | Command | Result |
|---|---|---|
| 2026-11-23 00:20 | `pytest tests/test_listen_dictation_controls.py tests/test_listening_pins.py -q -p no:cacheprovider` (`text.py` as at 250b2449) | FAIL as intended: 1 failed, 18 passed, 10 subtests passed in 2.82 s (`run4-unfixed-both.txt`). The failure: `PunctuationTests::test_bullet_point`, `'Shopping list: bullet point milk bullet point eggs' != 'Shopping list:\n- milk\n- eggs'`. Every other test (the pins) passes on the unchanged code |

| 2026-11-23 00:21–01:01 | `scripts/gate.py --targeted` for commit 1 (the pins, the bullet test held back) | exit 1: ruff F401, `NO_ENTER` imported but unused once the bullet test was held back (`gate2-commit1.txt`); the import was dropped from that commit |
| 2026-11-23 01:01–01:38 | the same gate, again | exit 0, every check PASS, targeted PASS (`gate3-commit1.txt`); committed as 29c60995 |
| 2026-11-23 01:54 | `pytest tests/test_listen_dictation_controls.py tests/test_listening_pins.py tests/test_dictation.py tests/test_voice_os.py -q -p no:cacheprovider` (after the `text.py` change, with `test_bullet_point` back) | PASS: 92 passed, 10 subtests passed in 14.40 s (`run5-fixed.txt`) |
