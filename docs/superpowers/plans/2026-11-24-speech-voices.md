# Voice Library Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans.

**Goal:** Choose reusable male/female reference voices for Thai speech.
**Architecture:** Dedicated voice store validates/normalizes uploaded clips and preserves transcripts; speech service prepares ComfyUI audio input and selects clone graph. The existing speech page embeds an upload/library panel.
**Tech Stack:** FastAPI, FFmpeg, Dots TTS, React/Next.js.
**Spec:** docs/superpowers/specs/2026-11-24-speech-voices-design.md

## Global Constraints
- Preserve existing speech and video behavior; no restart during video generation.
- Voice labels reflect user-provided samples, not automatic gender conversion.
- 3–15s, max20MiB, WAV/MP3/FLAC/OGG/M4A; require transcript.
- Safe generated file IDs and separate profile directory; local/remote ComfyUI supported.

## Review Focus
- Invalid/oversized/long uploads do not leave orphaned profiles.
- Missing selected profile fails explicitly; no silent fallback to random voice.
- Delete profile without affecting generated jobs or in-flight references.
- Re-upload to current ComfyUI instead of relying on stale cached remote paths.
- Race between polling, upload/delete and form selection must not reset the chosen voice.

### Task1 Backend
- [x] Add failing voice-store and cloning workflow tests.
- [x] Implement speech_voice_service.py, voice endpoints, clone selection/status and job metadata.
- [x] Run tests green including existing speech suite.

### Task2 Frontend
- [x] Add typed voice APIs and reusable voice-picker.tsx (upload, preview, labels, delete).
- [x] Wire picker, capability state, job display and reuse selection into speech-studio.
- [x] Verify typecheck, focused lint, and browser desktop/mobile/error interactions.

### Task3 Integration
- [x] Build production, safely restart backend/frontend when existing jobs finish.
- [x] Test real voice upload/cloning, preview/download, persistence; document usage.
- [x] Review and final focused checks. Leave existing uncommitted changes intact.

## Ledger
- Extending the currently authorized speech feature in the original workspace, which already contains its uncommitted implementation.
- Active video detected before implementation; will not restart/interrupt it.


## Verification
- 21 backend tests passed; TypeScript, focused lint and production build passed.
- Browser production UI: validated invalid short-clip rejection, real MP3 upload/preview, male/female categorization, selected profile deletion, separate forms, desktop/mobile without horizontal overflow.
- Real DotsTTSVoiceClone job554ddc3857fa4688ba73a5705c253469 completed: 4.32s MP3, 48kHz mono, from stored AI sample. In-flight backend restart preserved the job and voice library.
- Installed Dots TTS current_prompt compatibility patch and backup. H3 text-encoder workflow e9b52b0c-5d4e-4d9b-be80-9917db7a058b succeeded after voice cloning (38.80s); the previous pin-state exception did not recur. This is an encoder integration check, not a full video render.
- Fresh reviewer found no actionable defects. Generated male/female test profiles were deleted; the clearly named AI test profile remains for preview. No bundled male/female voices are claimed.
- Next.js feedback reporting pass: no qualifying Next.js issue candidates; connection failures during deliberate server restarts and expected upload validation errors were routine checks.
- No commits/pushes performed. Existing user changes retained.
