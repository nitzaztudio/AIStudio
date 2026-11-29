# Auto Video Editor Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Assemble episode videos, audio, local subtitles and End Cards from one studio page.

**Architecture:** One persistent file-backed editing worker in the existing FastAPI process. Immutable job snapshots feed a separate FFmpeg/Whisper pipeline; Next.js polls jobs and saves finished exports to existing history.

**Tech Stack:** Next.js 16.4.5, React 19, FastAPI, FFmpeg/FFprobe, faster-whisper CPU int8.

**Spec:** docs/superpowers/specs/2026-11-25-auto-video-editor-design.md (approved in conversation).

## Global Constraints

- Local transcription; single editing worker; no multiple Uvicorn workers.
- Preserve existing uncommitted work and source media.
- CPU int8 multilingual small model; Thai default; first-use model download.
- End Card still image, 1–30 seconds, default 5.
- Validate local paths, finite values, uploads and subtitle timings; shell-free subprocesses.

## Review Focus

- No-audio shots retain timeline duration and get silence.
- Reordering invalidates subtitles; stale transcription cannot overwrite newer edits.
- Restart and cancellation never publish partial results.
- Export remains downloadable if history synchronization fails.
- Offline/missing transcription dependencies do not prevent subtitle-free exports.

### Task 1: Draft models and durable job queue

Files: create `backend/app/services/editor_models.py`, `editor_service.py`, `backend/tests/test_editor.py`.

Interfaces: `EditorDraft` validates editable content; `EditorService(root)` owns draft CRUD, job submission/list/detail/cancel and worker lifecycle. `submit(draft_id, kind)` snapshots a draft; kinds are transcribe/export. Jobs have stable IDs, states, stages, snapshot and result.

- [x] Write and run failing unittest cases for unsafe paths/IDs, validation, subtitle invalidation, immutable jobs, restart, cancellation, stale transcription.
- [x] Implement atomic JSON persistence, one-worker execution, safe paths and lifecycle; run `python -m unittest discover -s backend/tests -p test_editor.py` with backend on PYTHONPATH. Expect all cases pass.

### Task 2: Media/transcription pipeline and API

Files: create `backend/app/services/editor_pipeline.py`, `backend/app/routers/editor.py`, `backend/tests/test_editor_pipeline.py`; modify backend main, requirements and config example.

Interfaces: `EditorPipeline(root).run(job, stage, cancelled)` returns result references. `EditorService` calls pipeline and persists result; router exposes `/api/editor/status`, `/drafts`, `/jobs`, `/end-cards`, subtitle/result downloads.

- [x] Write failing tests for real small fixtures: shot order, mixed dimensions/no audio, gain, End Card duration, SRT offsets/correction, cancellation/cleanup and invalid uploads.
- [x] Implement CPU transcription with VAD; bounded cancellable subprocesses, probing, normalized clip encodes, concat, gain/normalization/limiting, optional subtitle burn-in and publish-on-success.
- [x] Add capability checks, safe upload/serving, job/draft endpoints and lifecycle registration; run editor tests, including actual FFmpeg integration fixtures. Expect passes; disclose actual Whisper model test availability.

### Task 3: Single-page studio editor

Files: create `lib/editor.ts`, `components/editor/video-editor.tsx`, `app/(studio)/editor/page.tsx`; modify sidebar and topbar.

Interfaces: typed API matches backend draft/job models. Existing history GET supplies shot library; stable completed job IDs are upserted through history POST.

- [x] Build project-filtered library, ordered shot list/preview, saved episode drafts/duplicate, volume, editable subtitles, End Card upload, capabilities and job monitor with cancel/retry/download/history retry.
- [x] Prevent stale poll responses and duplicate submissions; keep unsaved form changes explicit and snapshots immutable.
- [x] Run lint, TypeScript and production build; browser-check real editor flow, failure states and narrow viewport. Browser plugin skill absent: regular Playwright is the fallback.

### Task 4: Review and documentation

Files: README editor setup/usage section, plan progress.

- [x] Document install/model cache/Thai font, offline operation, resource limits and single worker deployment.
- [x] Review completed diff, run focused backend suite and required frontend checks, fix concrete findings, and record limitations with evidence.
- [x] Next.js reporting pass: no qualifying feedback candidates remained; no feedback command needed. Leave all work in the user's workspace; no automatic commit of unrelated changes.

## Execution ledger

- Ruling: Execute inline after user's explicit instruction to start; no further plan approval checkpoint.
- Ruling: Git branch creation was sandbox denied; preserve all existing changes and implement in current workspace, without commits or destructive git operations.
- Pre-flight: Tasks 1–3 share `EditorDraft`/job JSON contracts; use snake_case consistently across Python and TypeScript.
- Task 1: complete — tests watched fail for missing modules, then pass; immutable snapshots, persistent queue, restart/cancel, revision conflict protection and history sync marker covered.
- Task 2: complete — real FFmpeg fixture tests pass, including mixed dimensions, missing audio, mute, image validation, End Card duration, corrected SRT and Thai burn-in. faster-whisper installed in existing backend venv; actual multilingual small model downloaded/cached under outputs/editor/models and Thai speech transcribed successfully.
- Task 3: complete — `npx.cmd tsc --noEmit` and scoped ESLint pass. Production build from an isolated source copy passed (18/18 pages, /editor present), preserving the running production server's .next directory. Playwright tested actual editing API and local model, while history/project library responses used synthetic fixtures; history failure and retry were deliberately injected.
- Task 4: complete — fresh reviewer found three data-loss/history issues; fixed with optimistic revisions and transcription merge, browser session recovery, durable history sync markers and file availability checks. Follow-up reviewer found no remaining important issues in those fixes.
- Final verification: backend full suite 53 tests passed; `node scripts/test-editor-draft.cjs` passed 7 assertions; scoped ESLint, TypeScript and `git diff --check` passed. Browser tested 390px viewport without horizontal overflow, duplicate draft, subtitle invalidation, unsaved SPA recovery and backend failure messages.
- Ruling: Whisper loading/transcription runs in a cancellable child process rather than the API thread; this permits backend shutdown to terminate native model work promptly.
- Deployment note: existing production frontend/backend on ports 3000/8000 remain untouched and serve the old build until rebuilt/restarted. QA servers used separate ports and synthetic media. No commits were made.
