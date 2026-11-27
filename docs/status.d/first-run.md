# first-run (W5-A of the completion run)

Branch `fix/first-run`, base `820742e3`. Panel findings D1, D2, D8 (lens D) and A4 (lens A).

- [x] D1 (a) `install` / `autostart on` refuse without `.venv/bin/python` →
  `tests/test_first_run.py::InstallTests` (5 tests)
- [x] D1 (b) the launcher leaves a line in `state/logs/panel.log` on a start without a terminal →
  `tests/test_first_run.py::LauncherTests`
- [x] D2 `check` fails without vosk → `tests/test_cli_check.py::RecognizerTests`
- [x] D8 `panel` help and `scripts/install.sh` comment → `tests/test_first_run.py::HelpTests`
- [x] A4 `scripts/acceptance_auto.py` fails on a wrong plan → `tests/test_first_run.py::AcceptanceAutoTests`

Notes and checkpoints: `state/verification/mission-2026-11-25/first-run/`.
