# Batch i1-cloud-disclosure-fix (fix/i1-cloud-disclosure-fix)

- Milestone: Phase C safety fixes before C1.1 (C1 design §9, Q6), the first of five: I-1, the fix. Its write-up and
  failing tests are on `main` (PR #61, `be0c6ca`); Ahmad approved D1–D8 as recommended, D3 included (2026-11-16).
- Scope: `voice_os.cloudsend` and the six capabilities (choose_option, open_best, find_folder, open_folder_for,
  summarize_page, summarize_it); `tests/test_cloud_disclosure.py` (the 16 markers off, 17 tests added: 19 before, 36 after); three tests
  updated and the C0.x pin (D7); the write-up's §11; user guide and AUTONOMY.md lines.
- Checklist:
  - the fix [x] (`684bb37`), the review's corrections [x] (`a41520d`), the re-check's [x] (`844fd50`);
  - whole suite [x] (`844fd50`: 2780 passed, 0 failed); gate [x];
  - mutations [x] (each caught);
  - independent review [x] (request changes, fixed; re-check approve; its last two test findings fixed, not checked
    again);
  - Ahmad's word on the folder list's parentheses, the theme phrase and N5 [ ]; merge (needs Ahmad) [ ];
  - live checks (MANUAL-PENDING, need Ahmad) [ ].
- Next: Ahmad's word on merging. `main`'s gate certification: no recorded whole-suite run names `be0c6ca` or a commit
  differing from it only in documents (#61 added tests), so a run at `main` is to be recorded by the integrator.
- Not started: I-4, I-5, I-9, I-3, C1.1.
