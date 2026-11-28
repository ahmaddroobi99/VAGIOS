# Test log — completion-run-5 — 2026-11-27

Branch `integrate/finish-2026-11-22`, worktree `.claude/worktrees/integrate-final`. It continues
`2026-11-27-completion-run-4.testlog.md`. Python: /home/ahmad/Desktop/OS/.venv/bin/python, run from the worktree
root, under `flock /home/ahmad/Desktop/OS/state/pytest.lock`. Times are MST. Raw outputs:
`state/verification/mission-2026-11-25/completion-run/`, `.../verify-<sha>/`, `.../certification/` and
`.../panel/` (local, ignored state).

| When | Command | Result |
|---|---|---|
| 15:28 | `scripts/gate.py --integrator --targeted --base 688296d0 --message-file …/completion-run/msg-green2.txt` (the fix commit 35652896) | PASS: exit 0, one advisory (`completion-run/gate-green2.txt`) |
| 15:28–15:45 | `verify_head.sh 35652896`: gate --committed, then the whole suite on a clean export | PASS: gate exit 0; ruff, mypy (185 files) and the catalogue check passed; 3857 passed, 3 warnings, 10273 subtests passed in 951.26 s (`verify-35652896/`) |
| 15:32–16:02 | the panel's security reviewer on a clean export of 35652896, then a second reviewer per release-blocking finding (each with its own probes, under the lock, with a throwaway home) | two release-blocking findings, both reproduced: B1 `probe_injection.log` 2 passed, `probe_local_only.log` 1 passed, `refute_probe.log` 3 passed; B2 `refute-B2_probe.log` 5 passed (a passing probe shows the defect) (`panel/B/`) |
| 16:42 | `integrate.py docs/first-run` (merge `--no-ff`, then the script's three checks) | merged as e153b9ea; no conflict. The script's checks passed. |
| 16:52 | `pytest -q -p no:cacheprovider tests/test_release_docs.py tests/test_traceability_refs.py` (the merged tree) | PASS: 21 passed, 57 subtests passed in 0.77 s (`completion-run/w5e-docs-tests.txt`) |
| 17:01–17:17 | `verify_head.sh e153b9ea`: gate --committed, then the whole suite on a clean export | PASS: gate exit 0; ruff, mypy (185 files) and the catalogue check passed; 3857 passed, 3 warnings, 10276 subtests passed in 949.56 s; 0 failures, 0 errors, 0 skipped in the JUnit totals (`verify-e153b9ea/`) |
| 17:18–17:26 | `scripts/test_all.sh --ref e153b9ea --only env,health,e2e,benchmark,phrases,voice_auto,voice_eval,soak,perf,instance` (all simulated or read-only: fakes, synthetic speech, dry runs; nothing on the desktop) | env PASS; health PASS (`./voice-os check` of the candidate's code on this machine, exit 0); e2e PASS (21 passed, 55 subtests); benchmark PASS (36 workflows, 36 passed, unsafe actions 0, false successes 0, network attempts 0); phrases PASS (23 of 23); voice_auto PASS (heard, scored: W1 2/2, W2 2/2, W4 1/2, W5 0/2, dictation 11/12); voice_eval PASS (commands 243/252, page 241/252, searches 11/12, sentences 1/2, topics 20/20); soak PASS (3 minutes, 210 rounds, memory growth after warm-up 2136 KiB, peak 112384 KiB, no problem); perf PASS (import 0.748 s, actor 1.3 ms, plan median 272.1 µs, 47.1 MiB); instance WARN (Voice OS is not running) (`certification/e153b9ea-final/`). voice_auto's PASS means the script ran: it does not compare its plan with the expected one (the panel's finding A4, fixed on the branch `fix/first-run`, not merged). |
| 17:27 | `idle_cert.sh env 0`: install checks on a clean export of e153b9ea with a throwaway home | `./voice-os check` with no `.venv`: the launcher's message, exit 1; `install`, `autostart status`, `autostart on`, `uninstall`: exit 0, the two entries written under the throwaway home and removed again. `install` says "Layla is in the applications menu." although the checkout has no `.venv` (the panel's finding D1, fixed on the branch `fix/first-run`, not merged) (`certification/e153b9ea-idle/install-isolated.txt`) |

Not run: any live sitting. MIC-06 to MIC-12, the speakers, real windows and real Firefox are MANUAL-PENDING. A
clean-checkout `pip install -r requirements.txt` was not run (a package download needs Ahmad's word).
