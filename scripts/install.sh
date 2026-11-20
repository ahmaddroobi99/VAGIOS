#!/bin/sh
# Add Layla (Voice OS) to the applications menu. Add --autostart to also start it at login.
exec "$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)/voice-os" install "$@"
