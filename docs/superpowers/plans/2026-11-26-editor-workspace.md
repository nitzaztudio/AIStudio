# H3 CUT implementation plan

**Goal:** Implement the user's reference editor with real export support for trim, split, range removal, crop, speed, fades, detached audio and music.

**Architecture:** Keep the existing durable editor queue, recovery, transcription and draft APIs. Extend backward-compatible draft fields and FFmpeg filters. Build a focused workspace, preview and timeline around existing draft persistence. Native execution in this session; preserve unrelated work in the working tree.

**Design:** Reference screenshot supplied by user: charcoal background, amber actions and selected clips, cyan playhead, magenta music. Library left, preview and timeline center, inspector right. Responsive stacked panels on small screens. Save/export in header; inspector tabs for clip, audio, subtitles, output. No nonfunctional tool buttons. Preview reflects trim, speed, crop, fades and music; final rendering remains authoritative for normalization and subtitle font.

**Tech stack:** Existing Next.js/React, CSS module, Python/Pydantic, FFmpeg. No new dependencies.

## Tasks
- [x] Add tests proving backwards compatibility, validation, trim/speed subtitle invalidation, export duration/dimensions/audio mixing, and silent sources.
- [x] Extend editor models, normalized audio upload/extraction endpoints, pipeline filter assembly and secure source validation.
- [x] Add tested timeline helpers for split/range removal, frame-aligned timing, fades and transcription merging.
- [x] Implement workspace panels, selected-clip preview, scrub/play, draggable timeline ordering, crop overlay, inspector, music and undo/redo.
- [x] Run backend suite, TypeScript, lint and helper tests; verify desktop/mobile and actual editing flow in browser.

## Verification
Backend suite: 61 tests passed. TypeScript and scoped ESLint passed; timeline/transcription helper assertions passed. Playwright tested trim, speed, undo/redo, split, drag reorder, duplicate/delete, crop presets/drag, extraction, music upload, draft persistence and actual portrait 60 fps export against a disposable backend. Desktop 1600×1000 and mobile 390×844 visually inspected. Built-in browser host was unavailable, so Playwright CLI was used. The running production services were left unchanged; restart with start.bat to rebuild and activate the new editor. Older backends are detected before saving/exporting new draft fields.

## Review focus
- Old drafts keep default trim, speed, crop, audio and output settings.
- Trim bounds and crops are validated against actual media; invalid files do not publish output.
- Subtitle identity changes with trim, speed and clip order, but not visual/volume edits.
- Timeline duration includes speed and end card, with music clipped to output duration.
- Undo/redo restores edits without losing current server revision or overwriting transcription.
