# Test log — system-design-current — 2026-11-20

Baseline: `9096ede6bbc378d8839d71474e7a21f09f1e8579`. Branch: `docs/system-design-current`.
Working directory: `/home/ahmad/Desktop/OS`. Date uses America/Vancouver.
Raw logs: `state/verification/system-design-current/` (local ignored evidence).

## Startup and launch

| Command | Actual result | Disposition |
|---|---|---|
| `.venv/bin/python --version` | `Python 3.14.4` | PASS |
| `/usr/bin/time -v -o state/verification/system-design-current/check.time ./voice-os check` (sandbox, stdout/stderr in `check.log`) | Exit 1. Both speech models and tools present; `Microphone: none listed`; GTK/accessibility available; sandbox could not see the existing local model server | FAIL in sandbox; not evidence of missing host hardware |
| Host process inventory via `/proc/*/cmdline` matching the `voice_os` module, printing only PID/RSS/cwd | Existing Voice OS PID 3130, RSS 22,188 KiB, cwd `/home/ahmad` | PASS, point observation only |
| Host `ss -ltn` | Existing listeners included 53, 631, 11434, 5345, 35089, 57130, 42865; no listener changed | PASS, inventory only |
| `/usr/bin/time -v -o state/verification/system-design-current/check-host.time ./voice-os check` (host; `check-host.log`) | Exit 0. Vosk small/lgraph paths; arecord, xdotool, tesseract, xclip, espeak, Firefox, ImageMagick; GTK/accessibility; DMIC, DMIC16kHz, HDA Analog microphones; Layla/Amy voice; hands-free off, autostart on | PASS startup availability check; not live microphone/speaker acceptance |
| Same host check, model readiness | Local `qwen3:4b` installed but 577 MiB available against 3,613 MiB required; small model not installed. Configured cloud routes printed; direct Claude key unset. No completion requested | Local inference unavailable at that observation; cloud responses unverified |
| `/usr/bin/time -v -o state/verification/system-design-current/launch.time ./voice-os` (host; `launch.log`) | Exit 0: `Voice OS is already running. Its window is in front.` | PASS existing-instance launcher acknowledgement; no restart/source reload certified |
| `/usr/bin/time -v -o state/verification/system-design-current/dry-run.time ./voice-os run --dry-run "open mousepad"` (host; `dry-run.log`) | Exit 0: `heard: open mousepad` and `Mousepad would be opened.` | PASS current-source deterministic command preview; speaker playback remains MANUAL-PENDING |

Measured short-command resources: host check wall 0.92 s, peak RSS 68,672 KiB, CPU 70%; launcher wall 0.75 s, peak RSS 68,720 KiB, CPU 73%. Existing process RSS above is not controlled idle memory. Live app peak, controlled idle CPU, voice latency and Stop latency remain unmeasured.

Fresh CLI dry run: wall 6.27 s, peak RSS 44,280 KiB, CPU 8%, exit 0. Timing includes the reply/output path; audible playback is not confirmed.

## Automated checks and shared test lock

| Command | Actual result | Disposition |
|---|---|---|
| `.venv/bin/ruff check src tests scripts` | Exit 0: `All checks passed!` | PASS; rerun captured as `ruff.log`/`ruff.time` |
| `PYTHONPATH=src .venv/bin/python scripts/capability_catalog.py --check` | Exit 0: `docs/CAPABILITIES.md is up to date` | PASS; captured as `catalog.log` |
| Source introspection with repository Python: count `src/voice_os/**/*.py`, `tests/**/test_*.py`, registry/packs and schemas | 185 source files, 174 test files; 159 registry capabilities with base tiers 71/63/19/6; browser registry adds installer; 23 packs; action format 4, task schema 4, context schema 2, `authgate.MODE` off | PASS, inventory only |
| First focused pytest command below, `flock -w 60` | Exit 1 after 60.00 s, 0% CPU, peak RSS 2,140 KiB, empty pytest log; lock not acquired and pytest did not start | NOT RUN: shared lock timeout, not a test failure |
| Second focused pytest command below, `flock -w 600` | Exit 1 after 10:00.00, 0% CPU, peak RSS 2,016 KiB, empty pytest log. The shared lock remained occupied and pytest never started | NOT RUN: lock timeout; no automated-suite pass claimed |
| `/home/ahmad/Desktop/OS/.venv/bin/python scripts/gate.py --checks size,append_only,categories,secrets,mic,logs` | Initial and final runs exited 0: PASS for all six selected checks; `OK: no violation of the checks that ran` | PASS selected documentation checks only; raw `docs-gate.log` and `docs-gate-final.log` |

Exact focused command (first run used `-w 60`, `pytest.time`, `pytest.log`; retry uses these paths):

```bash
/usr/bin/time -v -o state/verification/system-design-current/pytest-retry.time \
  flock -w 600 /home/ahmad/Desktop/OS/state/pytest.lock \
  .venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/test_voice_os.py tests/test_cli_flags.py tests/test_m2.py \
  tests/test_c1_contracts.py tests/test_authz.py tests/test_authgate.py \
  tests/test_effect_events.py tests/test_capability_contract.py \
  tests/test_aios_isolation.py tests/test_studio.py \
  tests/test_theater_episode.py tests/test_console_dashboard.py \
  > state/verification/system-design-current/pytest-retry.log 2>&1
```

No full-suite, full mypy, cloud completion, browser action or microphone recording was run for the document. No commit was made; the full pre-commit gate remains required before any later commit.

## Document review and manual acceptance

- Two read-only independent source reviews found corrections to hands-free default, private-tab Bridge behavior, configured model sends in restricted modes, omitted sharing defaults and effect recovery of dead writers. Those corrections were applied to the document.
- Initial Markdown inspection: 531 lines, 6,171 words, 71 links, 14 fence markers; only the not-yet-written session testlog link was missing. That file was then written.
- After writing the batch records, Python `pathlib`/regex validation resolved all 71 relative links, found 14 code-fence markers and no trailing whitespace in the four new Markdown files; `git diff --check` exited 0. Further final edits are checked again before handoff.
- Final validation after the test disposition and dry-run evidence were written: inline Python using `pathlib`, `re`, `hashlib` and `git diff --name-only` exited 0; document 535 lines / 6,403 words, all 71 links resolve, 14 balanced fence markers, no trailing whitespace, no source/test changes. Saved as `state/verification/system-design-current/document-check.json`, SHA-256 `a6a1c8ec60331716ef4d0d6ad28efa088296488065ed39a4e7188a2c57b31d58`. `git diff --check` exited 0. Diff scope: four new Markdown files plus nine appended ENV lines; nothing committed or pushed.
- Human-visible window, microphone, speakers, browser actions and stop-to-last-effect acceptance: **MANUAL-PENDING**.

Human steps:

1. Confirm the existing Layla details window is visible and its microphone indicator matches the saved hands-free setting. Turn hands-free off before a controlled push-to-talk check if needed.
2. Use push-to-talk for a harmless help/read phrase; confirm the transcript and spoken reply.
3. Follow the existing desktop/browser acceptance procedures, including rejecting an approval; report actual results.
4. During an appropriately controlled task, use the Stop button and measure the last side effect. Do not infer concurrent spoken Stop from the button path.
