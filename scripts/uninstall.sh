#!/bin/sh
# Remove the Voice OS menu and start-at-login entries. The repository and its state stay.
exec "$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)/voice-os" uninstall "$@"
