# Test log, batch docs-first-run (2026-11-27)

Documents only. Commands run from the worktree root with `/home/ahmad/Desktop/OS/.venv/bin/python`, under the shared
pytest lock. Raw outputs are in `state/verification/mission-2026-11-25/docs-first-run/` of the main checkout.

## D4 — first-run procedure (README, USER_GUIDE)

- At the base 820742e3: `python -m pytest -q tests/test_release_docs.py tests/test_traceability_refs.py` → 21 passed,
  54 subtests passed. PASS (the pins hold before the change).
- After the change: the same command → 21 passed, 54 subtests passed. PASS.
- `dpkg-query -W -f='${Status} ${Version}' <package>` for each of the 13 packages in step 1 → `install ok installed`
  for all (python3-venv 3.14.3, python3-gi 3.56.2, gir1.2-gtk-3.0 3.24.52, python3-pyatspi 2.58.1, alsa-utils,
  xdotool, wmctrl, x11-utils, tesseract-ocr 5.5.0, xclip, espeak 1.48.15, imagemagick 7.1.2, firefox snap shim). Reads
  only.
- MANUAL-PENDING (not run; needs a clean Ubuntu 26.04 Xfce machine and Ahmad's word for every install):
  1. On a fresh X11 Xfce login, clone the repository and `cd` into it.
  2. Run steps 1 to 4 of README "From a clean checkout to a running Layla" as written.
  3. `./voice-os check` → exit 0, `Desktop session: X11`.
  4. `./voice-os install` → `Layla is in the applications menu.`; the menu shows Layla.
  5. `./voice-os` → the orb appears, its lamp red; say "what can I say" → the list is spoken.
  6. Right-click the orb, Settings → Quit Layla → the orb and the details window close.
  Record each result; any step that fails is a correction to the README.

## D5 — USER_GUIDE "Status" and "Layla"

- `grep -c "^| HW" docs/HARDWARE_ACCEPTANCE_CHECKLIST.md` → 38; with "pending (not run)" → 38. Reads only.
- `python -m pytest -q tests/test_release_docs.py tests/test_traceability_refs.py` → 21 passed, 54 subtests passed.
  PASS.

## D6 — control names

- With the moved pin and the documents at D5: `python -m pytest -q tests/test_release_docs.py -k
  test_run_configure_disable_and_uninstall_are_there` → 4 failed (subtests Quit Layla, Start Layla when I log in, Open
  this window when Layla starts; "Quit Voice OS" still in README). FAIL, as intended.
- After the documents changed: `python -m pytest -q tests/test_release_docs.py tests/test_traceability_refs.py` → 21
  passed, 57 subtests passed. PASS.
- MANUAL-PENDING: on the screen, right-click the orb, open Settings, and compare the four labels and the first-run
  question with README "Configure, disable, update, and uninstall"; open the applications menu and find **Layla**.

## D7 — developer tools

- `/home/ahmad/Desktop/OS/.venv/bin/python -m pip list` (reads only) → pytest 9.0.3, mypy 1.19.1, ruff 0.16.10, vosk
  0.3.45, anthropic 1.15.0: the pins of `pyproject.toml`'s `dev` extra and `requirements.txt`.
- `python -m pytest -q tests/test_release_docs.py tests/test_traceability_refs.py` → 21 passed, 57 subtests passed.
  PASS.
- Not run: the `pip install` line (it downloads; needs Ahmad's word). MANUAL-PENDING on a clean machine.

## A2 — KNOWN_LIMITS rows

- `python -m pytest -q tests/test_release_docs.py tests/test_traceability_refs.py` → 21 passed, 57 subtests passed.
  PASS.
- Not run: the spoken phrases themselves (their results are the review panel's dry runs on fakes at 820742e3).
  MANUAL-PENDING: at the machine, say "open a terminal in my project folder", "copy notes.txt to the desktop" and
  "show the git status of my current repository", and compare the replies with KNOWN_LIMITS sections 1 and 2.7.
