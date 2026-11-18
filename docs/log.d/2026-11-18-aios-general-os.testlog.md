# Test log — aios-general-os integration (2026-11-18)

Integrator: merging the seven workstreams into `feat/aios-general-os`. Python: /home/ahmad/Desktop/OS/.venv/bin/python
(3.14.4). pytest and mypy ran under `flock /home/ahmad/Desktop/OS/state/pytest.lock`.

| When | Command | Result |
|---|---|---|
| after STUDIO (d54bebb) | `scripts/gate.py --targeted` | PASS (exit 0; advisories: uncertified base, batch-named records) |
| after the apps fix | `pytest tests/test_console_apps.py tests/test_console_server.py tests/test_studio_web.py` | PASS, 81 passed |
| after the apps fix (5ec053a) | `scripts/gate.py --targeted` | PASS |
| after NAV (5bf643f) | `scripts/gate.py --targeted` | PASS |
| after SAFETY (2ec8477) | `scripts/gate.py --targeted` | FAIL: 1 failed, 2499 passed — `tests/test_m6.py::ThisRepositoryTests::test_dry_run_of_the_readme_does_not_quote_it` ("Speech is the input." no longer the README's first sentence) |
| README fix (85eeebe) | `pytest tests/test_m6.py` | PASS, 17 passed |
| isolation test | `pytest tests/test_aios_isolation.py` | PASS, 5 passed, 350 subtests |
| isolation test, mutation | planted `import subprocess` and `from voice_os import keyactions` in theater/episode.py, then restored | FAIL as meant: 2 failed (imports, process) — the test catches it |
| isolation (c16b93f) | `scripts/gate.py --targeted` | PASS |
| EFFECTS merge, before the fixes | `pytest tests/test_c1_contracts.py tests/test_c1_owners.py tests/test_capability_contract.py tests/test_c0_ratchets.py tests/test_handsfree.py` | FAIL as expected: 18 failed (14 new capabilities without DECISIONS rows, page_control without golden tiers, 23 new direct phrases, T5 module lists) |
| after declaring the 14 contracts and pinning | same files plus test_editorext, test_ossettings, test_console_pack, test_equivalent_tiers | PASS, 180 passed, 2285 subtests |
| EFFECTS merge (fb898c3) | `scripts/gate.py --targeted` | PASS, every check including the new `contracts` |
| **whole suite at fb898c3** | `/usr/bin/time -v flock … pytest -q -p no:cacheprovider` | **PASS: 3110 passed, 0 failed, 8971 subtests, 397.96 s**; runner peak RSS 1,051,964 KiB, wall 6:44; output `state/backups/program/aios-2026-11-17/suite-fb898c3.txt` |
| render check at fb898c3 | headless Chrome (`google-chrome --headless=new`, throwaway profile) on `voice-os console --no-open --state <scratch copy>`: `/`, `#dashboard`, `#capabilities`, `#apps`, `/apps/studio/?project=os-a68e8a`, `/apps/theater/?id=…#t=1260` | PASS: 6 pages, 0 console errors; Studio shows 8 versions and the layered architecture, Theater the editor scene with real file text, Capabilities "Effects declared 160" |
| live checks | microphone, Firefox Bridge, real desktop settings, the console/Studio/Theater in Ahmad's own browser, a one-hour episode at 1× | MANUAL-PENDING (listed in each workstream's testlog and in the RC1 acceptance checklist) |
