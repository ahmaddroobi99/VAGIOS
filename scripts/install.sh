#!/bin/sh
# Add Layla (Voice OS) to the applications menu. Add --autostart to also start it at login.
# It only adds the menu entry (and the login entry): it installs no package and makes no .venv. Make the .venv first:
#   python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt
# Without it, nothing is added and ./voice-os prints that line (exit 1).
exec "$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)/voice-os" install "$@"
