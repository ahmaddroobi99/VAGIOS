# Status

**Milestone:** Cross-phase readiness work authorized; acceptance remains partial.
**Branch:** feat/end-to-end-readiness. Uncommitted. No merge/push.
**Authorization:** User asked to "make it work" (twice) after autonomous readiness
work. Package/model/API/system/setting gates retained. No background job installed.

## Implemented

- Dark/orange GTK window; Commands and editable in-memory Draft modes; Draft
  never runs spoken commands; explicit Mousepad insertion.
- Offline typography revision with exact approve/reject, expiry and undo;
  resume templates from supplied facts; restart-safe form versions; clipboard
  restore; no automatic model download; low-memory guard.
- Misheard follow-ups from the 2026-10-29 audit log fixed ("oh been you tube").
- 2026-10-30 video, sound and page controls (nine typed capabilities):
  - YouTube: "play the second video" (OCR, click on the title text, window
    title must match), "read the results".
  - Media via MPRIS: pause, play, next, skip ahead/back, what is playing.
    "pause"/"resume" mean the video only while one plays or is paused.
  - Volume via wpctl: set 0–150 percent, up, down, mute, sound on, read.
  - Firefox page: scroll, top/bottom, back, forward, reload, tabs.
  - Memory and disk answers; spoken refusals for sudo, deletion, shutdown.
- Recognizer: canonical command grammar; n-best readings; on a page a whole
  command phrase (rank 1, or within 1.0 of it) beats free speech; search words
  always come from the free pass.
- `scripts/voice_eval.py`: Piper-voiced evaluation, nothing played or recorded.

## Evidence

- pytest: 208 passed, 41 subtests, 4.98s; compileall and diff check clean.
- New modules controls/media/pagecontrol/sysinfo: strict mypy clean.
  Whole src strict mypy: 213 errors in 24 files (37 checked), unchanged.
- Voice evaluation (Ryan + Amy, 3 renderings each): commands 164/168, page
  163/168, searches 23/24, topics untouched 60/60, decode median 0.155s.
- Private-bus MPRIS stand-in: discovery, status, title, seek ±, pause, next PASS.
- Real backends, read only: memory, disk (236 of 303 GB free), volume 150%,
  "nothing is playing" — all verified.
- `./voice-os check` exit 0 with microphone sof-hda-dsp DMIC (plughw:0,6);
  panel launched 8 s with no traceback.
- Earlier probe: recognizer load 0.400s, idle CPU 0.018%, peak RSS 174116 KiB.
  Full-panel RSS/CPU and real speech latency remain unmeasured.

## Remaining acceptance / blockers

- MANUAL-PENDING (docs/MANUAL-ACCEPTANCE.md steps 1–17): live microphone,
  playing a result on your screen, MPRIS on your real Firefox, volume change,
  page keys in your Firefox, Draft/Mousepad, revision/undo, Stop latency.
- Known weak phrases: "mute" and "un mute" alone (use "mute everything",
  "sound on"). Only on-screen results can be picked. Headless capture of
  YouTube was unreliable, so the OCR rule rests on one real page.
- Not built: close/minimize/tile windows, screenshots, channel pages,
  summaries (AIOS §15a items 3, 6, 11, 13, 14).
- Full grammar/professional rewriting needs an approved model/provider.
- Ruff installation pending; whole-source strict typing still needs work.
- M5 tailoring/upload and recoverable form drafts incomplete; M6 approved
  edits absent; M7 failure matrix and performance incomplete.
- AIOS build spec (repo root and OS-req-Claudi/inbox) not started from this tree.

## Next gate

Run docs/MANUAL-ACCEPTANCE.md steps 11–17 first and report each reply.
Pending choices: commit this branch; development-tool installation; local
model versus cloud provider. Do not claim fully ready until human checks close.
