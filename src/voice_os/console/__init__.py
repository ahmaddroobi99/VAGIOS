"""The Voice OS console: a local, read-only web page for what Voice OS did (docs/aios/GENERAL_OS_DESIGN.md §3).

``voice-os console`` starts it on demand, never at login. It reads the state files (state/audit.jsonl, the task store,
the logs) and shows them; it never runs a capability, approves, types, clicks or starts anything.

- ``sources``: where each state file is, for a state folder.
- ``follow``: a text file read from its end and followed as it grows (rotation and truncation included).
- ``live``: audit records as voice → action → effect traces; the live feed of new traces and runtime log lines.
- ``dashboard``: the counts of the dashboard page (audit log, task store, memory log, model use).
- ``catalog``: the capability catalogue with tiers (and effects once capabilities declare them).
- ``apps``: the pages other packages plug in (studio, theater).
- ``security``: the token, the Host and Origin checks, safe static paths, the response headers.
- ``server``: the HTTP server (127.0.0.1 only, GET only) and its routes, Server-Sent Events included.
- ``cli``: ``voice-os console [--port N] [--no-open]``.
- ``embed`` and ``pack``: "open the console" by voice, the same server on a thread of the running Voice OS.

This module imports nothing, so a pack module under it stays a leaf (voice_os.packs).
"""
