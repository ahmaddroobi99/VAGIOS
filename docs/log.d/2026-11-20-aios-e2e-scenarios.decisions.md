# Decisions — aios-e2e-scenarios (2026-11-20)

1. **One file of scenario tests, on the public entry points.** `tests/test_e2e_scenarios.py` drives `Actor.accept`
   and `Engine.handle` with the suite's existing fakes and checks the reply, the fakes and files, and the C2 events
   read back from a temporary `state/effects.jsonl`. Alternative: extend each subsystem's own test file (spreads the
   certification over many files; harder to re-run at a final main).
2. **Isolation by an audit hook, not only by patches.** A `sys.addaudithook` hook, inert outside a scenario, refuses
   and records process starts and connections and records writes outside the sandbox, so a stray effect fails the
   test whatever import style the code uses; path constants and function defaults under state/ and config/ are
   pointed into the sandbox. Alternative: mock `subprocess` and `socket` (misses `from x import y` and lower layers).
3. **What is simulated, and how.** Scenario 7 calls what the Stop button calls (`panel.stop_now`: the token, then
   `Actor.halt`) from another thread; scenario 9 copies the state folder as it is on disk when the "process" ends
   during step 2, closes that process's effect log and starts a new actor on the copy. Both are labelled SIMULATED.
   Alternative for 9: kill a real child Python process (a process start; avoided under Ahmad's rule against real
   processes in these tests).
