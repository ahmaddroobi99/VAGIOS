# Test log: read-only exceptions named (branch docs/readonly-exceptions, 2026-11-14)

## 2026-11-14 — no behaviour change

- `src/voice_os/policy.py`: the module's AST equals main's apart from its docstring (`ast.dump` of both, with the
  docstring set aside: identical). `ruff check src/voice_os/policy.py` and `mypy --strict src/voice_os/policy.py`
  clean. PASS.
- Whole suite at `9e1bd2c` (on main `70c5423`): **2732 passed, 0 failed**, 6941 subtests passed in 386.84 s, the same
  count as main. `ruff`, `mypy --strict src` clean; `scripts/gate.py --committed` OK (1 advisory). PASS. Output:
  `state/backups/program/phase-c/fullrun-9e1bd2c.txt`, `verify-56-57.txt`.
