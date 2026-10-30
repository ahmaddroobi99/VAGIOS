#!/bin/sh
# Check the microphone, speech models, desktop tools, and start-at-login state.
root="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
"$root/voice-os" check
status=$?
"$root/voice-os" autostart status
exit "$status"
