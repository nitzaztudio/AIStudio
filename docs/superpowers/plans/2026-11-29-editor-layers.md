# Editor layers implementation plan

Goal: Editable video and text layers above the existing main sequence, saved in drafts, previewed and exported.

Architecture: An ordered layers union (video/text) uses absolute start/end on the main timeline. Later items draw above earlier items. Rectangles and font sizes use frame-relative coordinates. Main sequence/end card determines output length; layers are clipped to it. Video layers default muted, can trim and adjust speed/volume/crop/color/opacity. Text supports explicit newlines, Thai font, size, color, outline, background and bold. No automatic wrapping: user controls line breaks. Existing drafts default to no layers.

User opted to proceed with implementation and sensible defaults. No auto push is part of this task.

## Tasks
- [x] Contract/tests: validated layer types, source and timing bounds, legacy defaults, persistence, rendering tests with synthetic clips and Thai text.
- [x] Backend: isolated editor_layers module builds compositing graph and safe ASS text files; integrate export before existing subtitle/audio finish, add layer audio into music mix, font delivery and tools_version4.
- [x] UI: contract, helpers, layer inspector/list, add video from library, add text, timeline lanes, selection/duplicate/delete, drag timing and positioning, preview synchronized video and styled text.
- [x] Proof: FFmpeg pixels/timing/audio/text escaping, backend suite, frontend helpers, TypeScript/lint, isolated browser edit/save/reload/export. Update usage guide.

Constraints: no arbitrary media/font paths; text never enters executable/filter syntax; preview and export share positions, explicit line breaks, font files and times. Maximum8 video layers /32 total. Existing transcription remains based on the main sequence, excluding layer audio like music. Preserve existing playback clock. Avoid new dependencies and per-frame React updates.

## Verification
- Backend: 94 unittest cases pass, including FFmpeg pixel/timing/opacity/stack, Thai text, opt-in audio and transparent-video audio regression.
- API: legacy defaults, layer persistence, immutable export snapshots, duplicate drafts, missing media and text font capability checks.
- Frontend: TypeScript and targeted ESLint; six helper regression scripts.
- Browser plugin not available; used installed Playwright CLI with isolated Next3001/Backend8001 and synthetic local media. Desktop1600x1000/mobile390x844: add video/text, drag text, edit Thai/newlines/font size, save/reopen, duplicate/delete, simultaneous playback and real FFmpeg export passed. No runtime page errors in the final flow and no mobile horizontal viewport overflow.
- Manual screenshot/export comparison revealed ASS sizing differs from CSS em; corrected with font OS/2 metrics (see libass ass_font.c) and shared line height.
- Review fixed transparent-video audio mismatch and short-trim speed bounds.
- No production GPU generation or public publishing needed. Production servers were not restarted.
