# Editor media and finishing tools

User requested continuing the remaining four proposed improvements. Execute inline with a separate backend media task; preserve all existing uncommitted work.

## Design
- Add persistent import library for local MP4/MOV/MKV/WebM/AVI videos (max 500 MB/file) and PNG/JPEG/WebP images (max 10 MB/file). Convert images into 5-second video clips by default, with duration choice on import. Select multiple library clips and append in displayed order, respecting the existing 100-clip limit. Show partial-batch failures clearly.
- Request bounded cached waveform peaks from the backend, draw actual source audio aligned with trim/speed/loop on timeline, and provide persisted mute controls per main clip/music track without losing volume. Preview and export both honor mute; transcription continues using original speech.
- Frame-step preview buttons/keyboard arrows, frame time display, zoom-to-fit based on visible timeline width, and timeline auto-scroll to the current playhead.
- Export presets for original, YouTube 1080p, vertical 1080x1920 and square 1080; explicit original/720p/1080p output size. Preflight collects missing-media/timing/capability errors before queuing export; keep backend submission validation.
- Bump editor tools version to 6 to prevent older backends dropping mute/output settings.

## Tasks
- [x] Backend media import, cached waveforms and preflight; isolated focused/real FFmpeg tests (delegated).
- [x] Mute/output resolution contracts and render behavior; failing focused tests then implementation.
- [x] Library import/multiple selection, waveform/mute UI, frame stepping/fit, presets/preflight integration.
- [x] TypeScript/lint/JS and real render regressions, browser interactions and fresh review.
- [x] Update README/Thai guide, record verification and remaining boundaries.

## Ledger
- Images become ordinary clips so existing trimming, color, overlays and export work consistently. Original user files remain on disk; published imports use safe generated filenames.
- No Next.js feedback candidates retained at start.
- Focused JS/backend tests observed RED before helpers and contracts existed, then GREEN. Full backend integration suite passed 122 tests including real FFmpeg renders. New media tests:11 pass. Six JS editor suites pass (finishing, operations, draft, layers, playback, color). TypeScript and scoped ESLint pass.
- Fresh reviewer identified upload limits after multipart spooling and missing preflight duration/dimension checks. Added bounded route-local streaming multipart parser with header/file/body limits and cleanup; shared renderer constraints in preflight and included end card in renderer total bound. New early-rejection/chunked upload and size/duration regressions passed; reviewer independently verified fixes and all11 media tests.
- Browser plugin unavailable; installed Playwright CLI used. Isolated frontend3001 and real backend8011 with temporary output storage verified real video+PNG import, partial batch failure, selected batch append, real waveform, frame button/keyboard, fit zoom, actual preview mute, music mute, presets, collected preflight errors blocking queue and real successful queue snapshot. Imported image3s duration verified. Fixed ruler/padding overflow in Fit and mobile library clipping; desktop/mobile screenshots and DOM fit checks pass. Expected invalid-media QA HTTP400 is the console resource error; no page exceptions.
- Ruling: images normalize to normal clips, video imports normalize to MP4 30fps longest edge<=1920. UI/doc explain this, maximum20 files per batch,500MB video/10MB image. Imported metadata is durable and the newest500 items are listed. Transcript assembly intentionally ignores mute.
- Preflight is also enforced in the export API, with active checking status in the UI. Files may still disappear after validation; worker validation remains.
- README and Thai guide updated for tool version6 and workflow. Existing unrelated user changes preserved; no commit/push.
- Final Next.js feedback pass: no qualifying verified Next.js issue retained. Offline-font fallbacks and routine application CSS debugging were environment/application issues.
