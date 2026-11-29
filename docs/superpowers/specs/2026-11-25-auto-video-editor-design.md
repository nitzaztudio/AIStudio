# Auto Video Editor — design for approval

## Intent and agreed decisions

Produce consecutive drama episodes from existing generated shots through one web page: select shots, assemble with FFmpeg, adjust audio, generate subtitles and append an End Card. The user selected local transcription and an editing queue hosted in the existing FastAPI backend. No cloud transcription service is required.

## Approaches

- Selected: a persistent editing queue and one worker in the existing FastAPI application. Reuses local output files, executable discovery and media serving; jobs continue when the browser navigates away. Requires backend installation of a local transcription dependency.
- Considered: browser processing. Avoids a backend editing worker but consumes browser memory and requires the editing tab to remain open. Less suitable for repeated episode exports.

## Proposed first release

These defaults are implementation proposals, not additional user decisions.

### One editing page

Add `/editor` to studio navigation. Load completed videos from the existing history, with project filtering and shot previews. A timeline list supports adding, removing and moving shots up/down. Preserve the order explicitly; support one or more shots and allow reuse of a shot. Do not introduce frame-accurate trimming, transitions or a multitrack timeline in this release.

Each episode draft has a title, optional project ID, ordered shot paths, per-shot volume (0–200%, including mute), a master volume and optional loudness normalization. Save drafts on the backend with an ID so they can be reopened from another LAN browser. Duplicate a draft to prepare the next EP. Persisted draft and job records use atomic JSON writes under the configured output directory, following the existing file-based backend services; no Prisma migration is required.

The same page contains subtitle settings, End Card settings, export submission, job status, final video preview and downloads. Display real processing stages rather than fabricated percent completion. Failed requests retain the editable draft and explain the failure.

### Local subtitles

Use `faster-whisper`, default multilingual `small` model on CPU with int8 computation, language Thai by default with automatic language detection as an option. Limit processing to one editing job at a time to control CPU/RAM use and avoid consuming generation VRAM. Download the model on first use and cache it locally; show this requirement in setup/status. A configured local model directory permits subsequent offline use. Do not make model download part of web-page loading or application startup.

An explicit Generate subtitles action queues audio assembly and transcription for the selected shot order. Extract speech before master volume/normalization so muting or reducing output audio does not inadvertently erase transcription input. Preserve timestamps over silent shots; omit speech processing for shots with no audio. Use VAD to reduce text hallucinations over silence. Store and display timestamped segments for text correction before export, with backend timing validation. Changing shot order or clip selection invalidates generated subtitles and asks for regeneration. Volume-only changes do not invalidate timing.

Offer UTF-8 SRT download and optional burn-in with FFmpeg/libass. Preserve Thai text and require an available Thai-capable font for burn-in. Capability checks must explain missing FFmpeg, FFprobe, libass, font or Whisper dependency before the affected action. A no-speech result produces an empty subtitle list with an explanation, not invented dialogue. Export without subtitles remains available.

### End Card

Append an optional uploaded PNG/JPEG/WebP still image, held on the backend, with a duration of 1–30 seconds (default 5). This supports branded or text-heavy Thai cards without requiring FFmpeg to draw text. Show an image preview. Fit it within the export frame with padding and add silent audio. Reuse the saved image when duplicating drafts. Dynamic text templates and video End Cards are outside the initial scope.

### Rendering and output

Probe sources, normalize all clips to a shared even frame size based on the first shot, square pixels and 30 fps, and standardize audio to stereo 48 kHz. Preserve aspect ratio with padding. Generate silence for missing audio streams. Apply per-shot gain, concatenate in the specified order, apply optional EBU-style loudness normalization and master gain with peak limiting. Append the silent End Card; subtitle timings cover shot footage only. Export H.264/AAC MP4 with faststart, plus thumbnail, duration and optional SRT. Do not overwrite source files.

Write temporary files in a per-job directory, clean up after success/failure/cancellation, and publish final output only after rendering succeeds. Save job identity and result references before the UI records the result in existing history; use a stable ID to prevent duplicate history rows. Keep the export accessible from backend job history if saving to the existing Next.js history fails, with a retry option.

## Queue and API

Implement an editor router and service, separate from video generation and speech generation queues, but in the same FastAPI process and lifecycle. Single application process/worker deployment is supported initially; document that multiple Uvicorn workers are unsupported for this queue.

Provide capability status, draft list/create/update/duplicate, image upload, job creation/list/detail/cancel, corrected subtitle persistence and SRT download. Validate source files and settings at submission and again before execution. Job payloads are immutable snapshots of a draft, so subsequent edits cannot change a running export. Return the job ID immediately and poll it from the UI.

States: queued, running, completed, failed, cancelled. Stages include preparing, assembling audio, loading/downloading model, transcribing, rendering and finalizing. Store queued jobs before acknowledging them; restore them on startup. Mark interrupted running jobs failed with a retry action rather than silently resuming a partial encode. Cancellation terminates the active FFmpeg process and cooperatively stops transcription between segments; communicate that model loading may finish before cancellation completes. Shutdown must stop the worker without leaving an encoding subprocess behind.

## Boundaries and checks

Only resolve approved local media under the configured output root; reject traversal, escaped symlinks and arbitrary URLs. Use argument arrays without a shell for FFmpeg. Validate upload content/type/size, shot limits, finite volume values, subtitle timings and End Card duration. Uploaded End Cards use generated filenames. Never interpolate user text into shell commands or FFmpeg filter expressions.

Follow the repository's installed Next.js guides before coding. Preserve the existing uncommitted work. Builder chooses component composition, precise API names, resource limits and file organization consistent with existing conventions.

## Verification

Backend tests must cover path validation, draft persistence, queue restart/cancellation, subtitle offsets and corrections, and state transitions. Use tiny real FFmpeg fixtures to verify mixed dimensions, missing audio, shot order, gain, End Card duration, readable subtitle output and failed-render cleanup. Mock transcription in automated tests; separately report whether an actual model-backed local transcription was exercised. Run frontend lint/type checks and production build, and check the editor in the browser including empty/loading/error states and mobile layout. Do not claim a full transcription or render test if the local tools/model are unavailable.

## Approval

Approved by the user in conversation on 2026-11-25: “เริ่มได้เลย”. Implementation follows the linked plan in `../plans/2026-11-25-auto-video-editor.md`.
