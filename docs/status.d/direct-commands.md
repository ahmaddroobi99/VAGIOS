# Batch direct-commands (feat/direct-commands)

- Milestone: Ahmad's request of 2026-11-14, "remove layla and make the command direct": in hands-free, commands need
  no wake word; her name, voice and window title stay; tier 3 keeps "Layla, approve submit" or the button.
- Scope: `handsfree.Gate.admit` (one condition), the words people see (orb, window, Settings switch, spoken reply),
  README, user guide, architecture label; tests: one failing first, eight that pinned the old rule or words updated.
- Checklist: failing test first [x]; change [x]; targeted tests [x] (13 files, 397 passed); whole suite [x] (2738 passed, 0 failed at e2080fc);
  independent review [ ]; merge (needs Ahmad) [ ]; live check by Ahmad (MANUAL-PENDING) [ ].
- Risks: speech nearby that is a command now acts (tier 0-1 at once; tier 2 asks and a nearby "approve" grants it;
  tier 3 never without her name or the button).
