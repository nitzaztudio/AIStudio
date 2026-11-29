# Editor color grading

Goal: Add per-clip brightness (-100..100), contrast (0..200), saturation (0..200), temperature (-100..100), neutral defaults, five tone presets, reset and apply-to-all. Existing drafts remain neutral. Edits use existing save/recovery/undo and leave subtitle timing valid.

Design: Add a Color tab to the existing inspector. The preview uses an sRGB SVG matrix applied only to the video; export uses the same RGB coefficients before black padding and fades. A new backend capability version prevents older servers silently ignoring color fields. No changes to playback clock or source files.

- [x] Test validated persistence, bounds, neutral defaults and subtitle identity.
- [x] Implement shared numeric transform in TypeScript/Python; prove actual exported pixels change and neutral remains unchanged.
- [x] Add color inspector controls, preview transform and backend compatibility guard.
- [x] Verify tests, TypeScript/lint, browser editing/reset/undo and rendered layout.

Validation: Backend suite 66 tests passed, including actual monochrome/brightness, warm/cool rendering and unchanged black padding. TypeScript, scoped ESLint and all four frontend helper scripts passed. Browser tested presets, reset, Undo, apply-to-all, saved snapshot and actual export against an isolated backend. Synthetic gray frame: neutral preview RGB (128,128,128), warm preview (141,132,123), exported frame (137,130,122), within five code values per channel. Desktop 1600×1000 and mobile 390×844 inspected; no horizontal page overflow. Browser plugin was unavailable; used Playwright CLI.
