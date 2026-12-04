# Editor ease of use

User approved the proposed first four improvements; execute inline and preserve existing working changes.

## Design and implementation
- Debounced autosave after 2 seconds idle, last saved status, serialized saves, preserve newer local changes while requests run. Back off and show retry after failure; retain recovery. Never autosave an untouched empty draft or during a pointer gesture. Handle revision conflict by preserving local work and offering explicit reload/copy rather than overwriting.
- Pointer trim handles on video clips with frame snapping, speed-aware source limits and ripple layout. Keep numeric In/Out controls.
- Gesture history transaction: pointer-down captures baseline; all moves are one undo record; pointer-up ends, pointer-cancel restores baseline. Use for music/layer timeline drags and trim handles.
- Preserve stale captions and persist a backup before retiming. Map captions through source intervals when durations and clip identity are unambiguous. Otherwise retain text and mark stale, disabling burn/export of stale captions until regenerated. Provide original SRT download.

## Tasks and proof
- [x] Failing focused JS tests for trim math, gesture history, autosave response rebasing and subtitle mapping; implement helpers.
- [x] Backend backup validation/persistence tests, stale-caption preservation and transcription integration.
- [x] Integrate editor state, autosave controls, gesture callbacks and trim handles; subtitle warnings/downloads.
- [x] TypeScript/lint, focused JS/backend regressions, browser QA (save races, retry, drag+undo, trim, caption preservation), fresh review.

## Ledger
- Existing checkout contains related uncommitted work; edit in place without destructive Git operations.
- No verified Next.js feedback candidate at start.
- Helpers RED (missing module) then GREEN. Backend caption tests RED (dropped cues/backup) then GREEN. Updated old clear-caption assertion to match requested preservation.
- Subtitle mapping uses a reserved `retimed-v1` marker with a validated backup; backend replaces it with the canonical current timeline fingerprint. Avoids duplicate JS/Python hashing rules. Unknown duration, ambiguous repeated source intervals, or changed language preserve stale text and disable burning. Original SRT is downloadable.
- Tools version increased to 5 so old backends cannot silently drop caption backups. Updated restart guidance and removed outdated clear-subtitles documentation.
- Five JS suites passed (operations, draft, layers, playback, color). TypeScript and scoped ESLint passed. Backend editor suite: all 40 passed, including real FFmpeg render cases after adding the physical FFmpeg directory to this test process PATH (Python did not resolve the WinGet links).
- Browser plugin unavailable; installed Playwright CLI used with isolated frontend and mocked API transport plus a real generated MP4 fixture. Verified debounce, slow-save/local edit race, save revision rebasing, trim/caption mapping/backup, one-step trim/music Undo, save failure/manual retry, late save while switching drafts, pointer cancellation/clean recovery, conflict-copy preservation, visible timestamp and mobile width fit. Expected 503/409 QA responses explain the console resource errors; no application page exceptions.
- Fresh reviewer found no Critical/Important issues; requested delayed-save and pointer-cancel sequences were then executed successfully.
- Next.js feedback reporting pass: no qualifying verified issue retained; offline fonts/dev cache warnings are routine environment behavior.
