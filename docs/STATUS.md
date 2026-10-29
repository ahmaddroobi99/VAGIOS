# Status

**Milestone:** M6 is built. Allowlisted pages can open in Firefox in one step. M7 has not started.

**Approval in force:** You asked for one-step open of Grok, ChatGPT, Claude, Docs, and Colab, plus web search and dictation on those pages. The microphone was not changed. A dry run did not start Firefox.

## Verified

- `PYTHONPATH=src .venv/bin/python -m unittest tests.test_voice_os tests.test_m1 tests.test_m2 tests.test_m3 tests.test_m4 tests.test_m5 tests.test_m6 -q` ran 128 tests in 1.901 s, OK.
- `./voice-os run --dry-run "open grok"` and `open rock` said “Grok would be opened.” `search the web for cats` said “I would search the web for cats.” `--read-only "open claude"` refused. Firefox pid 50958 was unchanged.
- Dictation on those pages pastes text and does not press Enter. `open firefox` still does not launch Firefox.

## Not claimed

A person spoke the page names. ChatGPT, Google Docs, and Grok were opened. `search the web` was not heard as that phrase. Four later holds returned no spoken reply. Page text was not read back. Proofreading and M7 are not started.

## Gate

Reply with a letter:

1. Next milestone — A. Stay here until you approve M7 (recommended). B. Start M7 now.
2. The microphone — A. Keep the laptop mic and leave the C920 muted (recommended). B. Unmute the C920.
